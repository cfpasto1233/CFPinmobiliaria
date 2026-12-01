import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from pydantic import ValidationError

from app.api.deps import SessionDep, SuperUser
from app.crud.propiedad import (
    add_propiedad_foto,
    create_propiedad,
    delete_propiedad,
    delete_propiedad_foto,
    get_propiedad_by_id,
    get_propiedad_foto_by_id,
    list_propiedades,
    remove_video,
    reorder_propiedades,
    replace_foto_principal,
    set_video,
    update_propiedad,
)
from app.crud.solicitud_documento_propietario import (
    get_solicitud_documento_by_token,
    marcar_token_usado,
)
from app.schemas.propiedad import (
    DireccionOrden,
    OrdenPropiedades,
    PropiedadesPublic,
    PropiedadesReorder,
    PropiedadForm,
    PropiedadPublic,
    PropiedadUpdate,
    RuralUrbano,
    TipoInmueble,
    TipoParqueadero,
    TipoPropiedad,
    Vista,
)
from app.services import storage

router = APIRouter(prefix="/propiedades", tags=["propiedades"])


def _mensaje_error_validacion(exc: ValidationError) -> str:
    return " ".join(error["msg"].removeprefix("Value error, ") for error in exc.errors())


@router.get("/", response_model=PropiedadesPublic)
def read_propiedades(
    session: SessionDep,
    skip: int = 0,
    limit: int = 100,
    q: Annotated[str | None, Query(max_length=100)] = None,
    tipo: TipoPropiedad | None = None,
    tipo_inmueble: TipoInmueble | None = None,
    precio_min: Annotated[Decimal | None, Query(ge=0)] = None,
    precio_max: Annotated[Decimal | None, Query(ge=0)] = None,
    ordenar_por: OrdenPropiedades = "portada",
    direccion: DireccionOrden = "desc",
) -> PropiedadesPublic:
    items, count = list_propiedades(
        session=session,
        skip=skip,
        limit=limit,
        q=q,
        tipo=tipo,
        tipo_inmueble=tipo_inmueble,
        precio_min=precio_min,
        precio_max=precio_max,
        ordenar_por=ordenar_por,
        direccion=direccion,
    )
    return PropiedadesPublic(data=list(items), count=count)


@router.patch("/orden", response_model=PropiedadesPublic)
def reorder_propiedades_endpoint(
    session: SessionDep,
    _: SuperUser,
    reorder_in: PropiedadesReorder,
) -> PropiedadesPublic:
    items, count = reorder_propiedades(session=session, ids=reorder_in.ids)
    return PropiedadesPublic(data=list(items), count=count)


@router.get("/{propiedad_id}", response_model=PropiedadPublic)
def read_propiedad_by_id(propiedad_id: uuid.UUID, session: SessionDep) -> PropiedadPublic:
    propiedad = get_propiedad_by_id(session=session, propiedad_id=propiedad_id)
    if not propiedad:
        raise HTTPException(status_code=404, detail="Propiedad no encontrada.")
    return propiedad


@router.post("/", response_model=PropiedadPublic)
def create_propiedad_endpoint(
    session: SessionDep,
    _: SuperUser,
    # Los mismos límites que PropiedadForm, declarados aquí para que FastAPI los valide
    # como parte del request (422 con detalle por campo) antes de construir el schema:
    # si se dejan solo en PropiedadForm, un valor inválido revienta como ValidationError
    # sin capturar dentro del handler y termina en un 500 genérico.
    nombre: Annotated[str, Form(min_length=1, max_length=255)],
    descripcion: Annotated[str, Form(min_length=1)],
    ubicacion: Annotated[str, Form(min_length=1, max_length=255)],
    whatsapp: Annotated[str, Form(min_length=10, max_length=10, pattern=r"^\d{10}$")],
    precio: Annotated[Decimal, Form(gt=0)],
    tipo: Annotated[TipoPropiedad, Form()],
    tipo_inmueble: Annotated[TipoInmueble, Form()],
    foto_principal: Annotated[UploadFile, File()],
    banos: Annotated[int | None, Form(ge=0)] = None,
    habitaciones: Annotated[int | None, Form(ge=0)] = None,
    tiene_parqueadero: Annotated[bool, Form()] = False,
    num_parqueaderos: Annotated[int | None, Form(ge=0)] = None,
    tipo_parqueadero: Annotated[TipoParqueadero | None, Form()] = None,
    area_construida: Annotated[Decimal | None, Form(gt=0)] = None,
    area_lote: Annotated[Decimal | None, Form(gt=0)] = None,
    frente: Annotated[Decimal | None, Form(gt=0)] = None,
    fondo: Annotated[Decimal | None, Form(gt=0)] = None,
    antiguedad: Annotated[int | None, Form(ge=0)] = None,
    piso: Annotated[int | None, Form()] = None,
    vista: Annotated[Vista | None, Form()] = None,
    balcon: Annotated[bool, Form()] = False,
    terraza: Annotated[bool, Form()] = False,
    patio: Annotated[bool, Form()] = False,
    bodega: Annotated[bool, Form()] = False,
    zona_bbq: Annotated[bool, Form()] = False,
    piscina: Annotated[bool, Form()] = False,
    cocina: Annotated[bool, Form()] = False,
    zona_lavanderia: Annotated[bool, Form()] = False,
    conjunto_cerrado: Annotated[bool, Form()] = False,
    tiene_administracion: Annotated[bool, Form()] = False,
    valor_administracion: Annotated[Decimal | None, Form(ge=0)] = None,
    zonas_comunes: Annotated[str | None, Form()] = None,
    actividad: Annotated[str | None, Form()] = None,
    rural_urbano: Annotated[RuralUrbano | None, Form()] = None,
    tiene_servicios: Annotated[bool, Form()] = False,
    tiene_alcantarillado: Annotated[bool, Form()] = False,
    tiene_acueducto: Annotated[bool, Form()] = False,
    permite_permuta: Annotated[bool, Form()] = False,
    adicionales: Annotated[str | None, Form()] = None,
    tiene_gravamenes: Annotated[bool, Form()] = False,
    tiene_hipoteca: Annotated[bool, Form()] = False,
    video: Annotated[UploadFile | None, File()] = None,
) -> PropiedadPublic:
    # Qué campos son obligatorios/aplican depende de tipo_inmueble — esa matriz
    # vive en el model_validator de PropiedadForm y no se puede expresar con
    # Form(), así que se captura acá y se traduce a un 422 con mensaje claro en
    # vez de dejarlo reventar como 500.
    try:
        form = PropiedadForm(
            nombre=nombre,
            descripcion=descripcion,
            ubicacion=ubicacion,
            whatsapp=whatsapp,
            precio=precio,
            tipo=tipo,
            tipo_inmueble=tipo_inmueble,
            banos=banos,
            habitaciones=habitaciones,
            tiene_parqueadero=tiene_parqueadero,
            num_parqueaderos=num_parqueaderos,
            tipo_parqueadero=tipo_parqueadero,
            area_construida=area_construida,
            area_lote=area_lote,
            frente=frente,
            fondo=fondo,
            antiguedad=antiguedad,
            piso=piso,
            vista=vista,
            balcon=balcon,
            terraza=terraza,
            patio=patio,
            bodega=bodega,
            zona_bbq=zona_bbq,
            piscina=piscina,
            cocina=cocina,
            zona_lavanderia=zona_lavanderia,
            conjunto_cerrado=conjunto_cerrado,
            tiene_administracion=tiene_administracion,
            valor_administracion=valor_administracion,
            zonas_comunes=zonas_comunes,
            actividad=actividad,
            rural_urbano=rural_urbano,
            tiene_servicios=tiene_servicios,
            tiene_alcantarillado=tiene_alcantarillado,
            tiene_acueducto=tiene_acueducto,
            permite_permuta=permite_permuta,
            adicionales=adicionales,
            tiene_gravamenes=tiene_gravamenes,
            tiene_hipoteca=tiene_hipoteca,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=_mensaje_error_validacion(exc)) from exc
    storage.validate_image(foto_principal)
    key = storage.upload_image(foto_principal, folder="propiedades")
    video_key = None
    if video is not None:
        storage.validate_video(video)
        video_key = storage.upload_video(video, folder="propiedades")
    return create_propiedad(session=session, form=form, foto_principal_key=key, video_key=video_key)


@router.post("/publicar-con-token/{token}", response_model=PropiedadPublic)
def create_propiedad_con_token_endpoint(
    token: str,
    session: SessionDep,
    # Mismo bloque de Form() que create_propiedad_endpoint — FastAPI resuelve los
    # parámetros por introspección de firma, así que no se puede compartir; en vez de
    # SuperUser, el "acceso" lo da un link único de 48h generado por el superadmin al
    # validar los documentos del propietario (ver solicitudes_documentos_propietario.py).
    nombre: Annotated[str, Form(min_length=1, max_length=255)],
    descripcion: Annotated[str, Form(min_length=1)],
    ubicacion: Annotated[str, Form(min_length=1, max_length=255)],
    whatsapp: Annotated[str, Form(min_length=10, max_length=10, pattern=r"^\d{10}$")],
    precio: Annotated[Decimal, Form(gt=0)],
    tipo: Annotated[TipoPropiedad, Form()],
    tipo_inmueble: Annotated[TipoInmueble, Form()],
    foto_principal: Annotated[UploadFile, File()],
    banos: Annotated[int | None, Form(ge=0)] = None,
    habitaciones: Annotated[int | None, Form(ge=0)] = None,
    tiene_parqueadero: Annotated[bool, Form()] = False,
    num_parqueaderos: Annotated[int | None, Form(ge=0)] = None,
    tipo_parqueadero: Annotated[TipoParqueadero | None, Form()] = None,
    area_construida: Annotated[Decimal | None, Form(gt=0)] = None,
    area_lote: Annotated[Decimal | None, Form(gt=0)] = None,
    frente: Annotated[Decimal | None, Form(gt=0)] = None,
    fondo: Annotated[Decimal | None, Form(gt=0)] = None,
    antiguedad: Annotated[int | None, Form(ge=0)] = None,
    piso: Annotated[int | None, Form()] = None,
    vista: Annotated[Vista | None, Form()] = None,
    balcon: Annotated[bool, Form()] = False,
    terraza: Annotated[bool, Form()] = False,
    patio: Annotated[bool, Form()] = False,
    bodega: Annotated[bool, Form()] = False,
    zona_bbq: Annotated[bool, Form()] = False,
    piscina: Annotated[bool, Form()] = False,
    cocina: Annotated[bool, Form()] = False,
    zona_lavanderia: Annotated[bool, Form()] = False,
    conjunto_cerrado: Annotated[bool, Form()] = False,
    tiene_administracion: Annotated[bool, Form()] = False,
    valor_administracion: Annotated[Decimal | None, Form(ge=0)] = None,
    zonas_comunes: Annotated[str | None, Form()] = None,
    actividad: Annotated[str | None, Form()] = None,
    rural_urbano: Annotated[RuralUrbano | None, Form()] = None,
    tiene_servicios: Annotated[bool, Form()] = False,
    tiene_alcantarillado: Annotated[bool, Form()] = False,
    tiene_acueducto: Annotated[bool, Form()] = False,
    permite_permuta: Annotated[bool, Form()] = False,
    adicionales: Annotated[str | None, Form()] = None,
    tiene_gravamenes: Annotated[bool, Form()] = False,
    tiene_hipoteca: Annotated[bool, Form()] = False,
    video: Annotated[UploadFile | None, File()] = None,
) -> PropiedadPublic:
    solicitud = get_solicitud_documento_by_token(session=session, token=token)
    if not solicitud:
        raise HTTPException(
            status_code=410, detail="Este link no es válido, ya expiró o ya fue utilizado."
        )
    # El campo de video en el formulario público solo se habilita para planes que lo
    # incluyen — se valida también acá y no solo ocultando el campo en el frontend.
    if video is not None and solicitud.plan_contratado not in ("estandar", "premium"):
        raise HTTPException(status_code=400, detail="Tu plan no incluye la opción de subir video.")
    try:
        form = PropiedadForm(
            nombre=nombre,
            descripcion=descripcion,
            ubicacion=ubicacion,
            whatsapp=whatsapp,
            precio=precio,
            tipo=tipo,
            tipo_inmueble=tipo_inmueble,
            banos=banos,
            habitaciones=habitaciones,
            tiene_parqueadero=tiene_parqueadero,
            num_parqueaderos=num_parqueaderos,
            tipo_parqueadero=tipo_parqueadero,
            area_construida=area_construida,
            area_lote=area_lote,
            frente=frente,
            fondo=fondo,
            antiguedad=antiguedad,
            piso=piso,
            vista=vista,
            balcon=balcon,
            terraza=terraza,
            patio=patio,
            bodega=bodega,
            zona_bbq=zona_bbq,
            piscina=piscina,
            cocina=cocina,
            zona_lavanderia=zona_lavanderia,
            conjunto_cerrado=conjunto_cerrado,
            tiene_administracion=tiene_administracion,
            valor_administracion=valor_administracion,
            zonas_comunes=zonas_comunes,
            actividad=actividad,
            rural_urbano=rural_urbano,
            tiene_servicios=tiene_servicios,
            tiene_alcantarillado=tiene_alcantarillado,
            tiene_acueducto=tiene_acueducto,
            permite_permuta=permite_permuta,
            adicionales=adicionales,
            tiene_gravamenes=tiene_gravamenes,
            tiene_hipoteca=tiene_hipoteca,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=_mensaje_error_validacion(exc)) from exc
    storage.validate_image(foto_principal)
    key = storage.upload_image(foto_principal, folder="propiedades")
    video_key = None
    if video is not None:
        storage.validate_video(video)
        video_key = storage.upload_video(video, folder="propiedades")
    propiedad = create_propiedad(
        session=session,
        form=form,
        foto_principal_key=key,
        destacada=True,
        solicitud_documento_id=solicitud.id,
        video_key=video_key,
    )
    marcar_token_usado(session=session, db_obj=solicitud)
    return propiedad


@router.patch("/{propiedad_id}", response_model=PropiedadPublic)
def update_propiedad_endpoint(
    propiedad_id: uuid.UUID,
    session: SessionDep,
    _: SuperUser,
    propiedad_in: PropiedadUpdate,
) -> PropiedadPublic:
    propiedad = get_propiedad_by_id(session=session, propiedad_id=propiedad_id)
    if not propiedad:
        raise HTTPException(status_code=404, detail="Propiedad no encontrada.")
    return update_propiedad(session=session, db_obj=propiedad, obj_in=propiedad_in)


@router.delete("/{propiedad_id}")
def delete_propiedad_endpoint(
    propiedad_id: uuid.UUID,
    session: SessionDep,
    _: SuperUser,
) -> dict[str, str]:
    propiedad = get_propiedad_by_id(session=session, propiedad_id=propiedad_id)
    if not propiedad:
        raise HTTPException(status_code=404, detail="Propiedad no encontrada.")
    keys = delete_propiedad(session=session, db_obj=propiedad)
    for key in keys:
        storage.delete_object(key)
    return {"message": "Propiedad deleted"}


@router.post("/{propiedad_id}/foto-principal", response_model=PropiedadPublic)
def replace_foto_principal_endpoint(
    propiedad_id: uuid.UUID,
    session: SessionDep,
    _: SuperUser,
    file: Annotated[UploadFile, File()],
) -> PropiedadPublic:
    propiedad = get_propiedad_by_id(session=session, propiedad_id=propiedad_id)
    if not propiedad:
        raise HTTPException(status_code=404, detail="Propiedad no encontrada.")
    storage.validate_image(file)
    key = storage.upload_image(file, folder="propiedades")
    old_key = replace_foto_principal(session=session, propiedad=propiedad, key=key)
    storage.delete_object(old_key)
    return propiedad


@router.post("/{propiedad_id}/video", response_model=PropiedadPublic)
def set_video_endpoint(
    propiedad_id: uuid.UUID,
    session: SessionDep,
    _: SuperUser,
    file: Annotated[UploadFile, File()],
) -> PropiedadPublic:
    propiedad = get_propiedad_by_id(session=session, propiedad_id=propiedad_id)
    if not propiedad:
        raise HTTPException(status_code=404, detail="Propiedad no encontrada.")
    storage.validate_video(file)
    key = storage.upload_video(file, folder="propiedades")
    old_key = set_video(session=session, propiedad=propiedad, key=key)
    if old_key:
        storage.delete_object(old_key)
    return propiedad


@router.delete("/{propiedad_id}/video", response_model=PropiedadPublic)
def remove_video_endpoint(
    propiedad_id: uuid.UUID,
    session: SessionDep,
    _: SuperUser,
) -> PropiedadPublic:
    propiedad = get_propiedad_by_id(session=session, propiedad_id=propiedad_id)
    if not propiedad:
        raise HTTPException(status_code=404, detail="Propiedad no encontrada.")
    old_key = remove_video(session=session, propiedad=propiedad)
    if old_key:
        storage.delete_object(old_key)
    return propiedad


@router.post("/{propiedad_id}/fotos", response_model=PropiedadPublic)
def add_foto_endpoint(
    propiedad_id: uuid.UUID,
    session: SessionDep,
    _: SuperUser,
    file: Annotated[UploadFile, File()],
) -> PropiedadPublic:
    propiedad = get_propiedad_by_id(session=session, propiedad_id=propiedad_id)
    if not propiedad:
        raise HTTPException(status_code=404, detail="Propiedad no encontrada.")
    storage.validate_image(file)
    key = storage.upload_image(file, folder="propiedades")
    add_propiedad_foto(session=session, propiedad=propiedad, key=key, orden=len(propiedad.fotos))
    session.refresh(propiedad)
    return propiedad


@router.delete("/{propiedad_id}/fotos/{foto_id}", response_model=PropiedadPublic)
def delete_foto_endpoint(
    propiedad_id: uuid.UUID,
    foto_id: uuid.UUID,
    session: SessionDep,
    _: SuperUser,
) -> PropiedadPublic:
    propiedad = get_propiedad_by_id(session=session, propiedad_id=propiedad_id)
    if not propiedad:
        raise HTTPException(status_code=404, detail="Propiedad no encontrada.")
    foto = get_propiedad_foto_by_id(session=session, foto_id=foto_id)
    if not foto or foto.propiedad_id != propiedad_id:
        raise HTTPException(status_code=404, detail="Foto no encontrada.")
    key = delete_propiedad_foto(session=session, db_obj=foto)
    storage.delete_object(key)
    session.refresh(propiedad)
    return propiedad
