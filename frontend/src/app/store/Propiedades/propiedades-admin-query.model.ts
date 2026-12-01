import { TipoInmueble } from './propiedad-form.model';

// 'portada' es el orden manual (drag & drop) que define qué propiedades salen en el inicio.
export type PropiedadesAdminOrden = 'recientes' | 'antiguas' | 'precio-desc' | 'precio-asc' | 'portada';

export interface PropiedadesAdminQuery {
  q: string;
  tipo: 'venta' | 'arriendo' | 'oferta' | null;
  tipoInmueble: TipoInmueble | null;
  precioMin: number | null;
  precioMax: number | null;
  orden: PropiedadesAdminOrden;
  page: number;
}

export const initialPropiedadesAdminQuery: PropiedadesAdminQuery = {
  q: '',
  tipo: null,
  tipoInmueble: null,
  precioMin: null,
  precioMax: null,
  orden: 'recientes',
  page: 1,
};

export function countAdminFilters(query: PropiedadesAdminQuery): number {
  return [query.q.trim() || null, query.tipo, query.tipoInmueble, query.precioMin, query.precioMax].filter(
    (value) => value !== null,
  ).length;
}

// Solo viendo el orden de portada completo (sin filtros) las posiciones en pantalla son las
// reales; en cualquier otra vista reordenar sobrescribiría el orden con uno parcial.
export function isVistaPortada(query: PropiedadesAdminQuery): boolean {
  return query.orden === 'portada' && countAdminFilters(query) === 0;
}

// La vista de portada trae hasta 100 de una vez para poder arrastrar entre ellas.
export function adminPageSize(query: PropiedadesAdminQuery): number {
  return isVistaPortada(query) ? 100 : 20;
}
