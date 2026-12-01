import uuid
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.propiedad import Propiedad
from app.models.propiedad_foto import PropiedadFoto
from app.schemas.propiedad import (
    DireccionOrden,
    OrdenPropiedades,
    PropiedadForm,
    PropiedadUpdate,
    TipoInmueble,
    TipoPropiedad,
)

# Para que "narino" encuentre "Nariño" y "bogota" encuentre "Bogotá" sin depender
# de la extensión unaccent de PostgreSQL (que exigiría una migración).
_CON_TILDE = "áéíóúüñ"
_SIN_TILDE = "aeiouun"


def create_propiedad(
    *,
    session: Session,
    form: PropiedadForm,
    foto_principal_key: str,
    destacada: bool = False,
    solicitud_documento_id: uuid.UUID | None = None,
    video_key: str | None = None,
) -> Propiedad:
    max_orden = session.scalar(select(func.max(Propiedad.orden))) or 0
    # Los nombres de PropiedadForm calzan 1:1 con las columnas de Propiedad, así
    # que se pasan tal cual en vez de listarlas a mano (evita que este función se
    # desincronice cada vez que se agrega un campo de detalle nuevo).
    db_obj = Propiedad(
        **form.model_dump(),
        foto_principal_key=foto_principal_key,
        orden=max_orden + 1,
        destacada=destacada,
        solicitud_documento_id=solicitud_documento_id,
        video_key=video_key,
    )
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def update_propiedad(*, session: Session, db_obj: Propiedad, obj_in: PropiedadUpdate) -> Propiedad:
    data = obj_in.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(db_obj, field, value)
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def _orden_propiedades(ordenar_por: OrdenPropiedades, direccion: DireccionOrden) -> tuple:
    # El id al final desempata y mantiene estable la paginación.
    if ordenar_por == "portada":
        # Orden manual (drag & drop del admin): es el que usan la landing y los listados
        # públicos, y no admite invertirse.
        return (
            Propiedad.destacada.desc(),
            Propiedad.orden.asc(),
            Propiedad.created_at.asc(),
            Propiedad.id,
        )
    columna = Propiedad.precio if ordenar_por == "precio" else Propiedad.created_at
    principal = columna.asc() if direccion == "asc" else columna.desc()
    return (principal, Propiedad.created_at.desc(), Propiedad.id)


def list_propiedades(
    *,
    session: Session,
    skip: int = 0,
    limit: int = 100,
    q: str | None = None,
    tipo: TipoPropiedad | None = None,
    tipo_inmueble: TipoInmueble | None = None,
    precio_min: Decimal | None = None,
    precio_max: Decimal | None = None,
    ordenar_por: OrdenPropiedades = "portada",
    direccion: DireccionOrden = "desc",
) -> tuple[list[Propiedad], int]:
    filtros = []
    if q and q.strip():
        termino = q.strip().lower().translate(str.maketrans(_CON_TILDE, _SIN_TILDE))
        filtros.append(
            or_(
                *(
                    func.translate(func.lower(columna), _CON_TILDE, _SIN_TILDE).contains(
                        termino, autoescape=True
                    )
                    for columna in (Propiedad.nombre, Propiedad.ubicacion)
                )
            )
        )
    if tipo is not None:
        filtros.append(Propiedad.tipo == tipo)
    if tipo_inmueble is not None:
        filtros.append(Propiedad.tipo_inmueble == tipo_inmueble)
    if precio_min is not None:
        filtros.append(Propiedad.precio >= precio_min)
    if precio_max is not None:
        filtros.append(Propiedad.precio <= precio_max)

    count = session.scalar(select(func.count()).select_from(Propiedad).where(*filtros))
    items = session.scalars(
        select(Propiedad)
        .where(*filtros)
        .order_by(*_orden_propiedades(ordenar_por, direccion))
        .offset(skip)
        .limit(limit)
    ).all()
    return list(items), count or 0


def reorder_propiedades(*, session: Session, ids: list[uuid.UUID]) -> tuple[list[Propiedad], int]:
    propiedades = session.scalars(select(Propiedad).where(Propiedad.id.in_(ids))).all()
    by_id = {propiedad.id: propiedad for propiedad in propiedades}
    for index, propiedad_id in enumerate(ids):
        propiedad = by_id.get(propiedad_id)
        if propiedad is not None:
            propiedad.orden = index
    session.commit()
    return list_propiedades(session=session)


def get_propiedad_by_id(*, session: Session, propiedad_id: uuid.UUID) -> Propiedad | None:
    return session.get(Propiedad, propiedad_id)


def delete_propiedad(*, session: Session, db_obj: Propiedad) -> list[str]:
    keys = [db_obj.foto_principal_key] + [foto.key for foto in db_obj.fotos]
    if db_obj.video_key:
        keys.append(db_obj.video_key)
    session.delete(db_obj)
    session.commit()
    return keys


def add_propiedad_foto(*, session: Session, propiedad: Propiedad, key: str, orden: int) -> PropiedadFoto:
    db_obj = PropiedadFoto(propiedad_id=propiedad.id, key=key, orden=orden)
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def get_propiedad_foto_by_id(*, session: Session, foto_id: uuid.UUID) -> PropiedadFoto | None:
    return session.get(PropiedadFoto, foto_id)


def delete_propiedad_foto(*, session: Session, db_obj: PropiedadFoto) -> str:
    key = db_obj.key
    session.delete(db_obj)
    session.commit()
    return key


def replace_foto_principal(*, session: Session, propiedad: Propiedad, key: str) -> str:
    old_key = propiedad.foto_principal_key
    propiedad.foto_principal_key = key
    session.add(propiedad)
    session.commit()
    session.refresh(propiedad)
    return old_key


def set_video(*, session: Session, propiedad: Propiedad, key: str) -> str | None:
    old_key = propiedad.video_key
    propiedad.video_key = key
    session.add(propiedad)
    session.commit()
    session.refresh(propiedad)
    return old_key


def remove_video(*, session: Session, propiedad: Propiedad) -> str | None:
    old_key = propiedad.video_key
    propiedad.video_key = None
    session.add(propiedad)
    session.commit()
    session.refresh(propiedad)
    return old_key
