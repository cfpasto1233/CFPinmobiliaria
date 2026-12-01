import { createReducer, on } from '@ngrx/store';
import { PropiedadPublic } from '../../../client';
import {
  PropiedadesAdminQuery,
  adminPageSize,
  initialPropiedadesAdminQuery,
  isVistaPortada,
} from './propiedades-admin-query.model';
import { PropiedadesActions } from './propiedades.actions';

export interface PropiedadesState {
  items: PropiedadPublic[];
  selected: PropiedadPublic | null;
  count: number;
  loading: boolean;
  error: string | null;
  admin: PropiedadesAdminState;
}

export interface PropiedadesAdminState {
  items: PropiedadPublic[];
  count: number;
  query: PropiedadesAdminQuery;
  loading: boolean;
  error: string | null;
}

const initialState: PropiedadesState = {
  items: [],
  selected: null,
  count: 0,
  loading: false,
  error: null,
  admin: {
    items: [],
    count: 0,
    query: initialPropiedadesAdminQuery,
    loading: false,
    error: null,
  },
};

function requestAdmin(state: PropiedadesState, query = state.admin.query): PropiedadesState {
  return { ...state, error: null, admin: { ...state.admin, query, loading: true, error: null } };
}

function reorderByIds(items: PropiedadPublic[], ids: string[]): PropiedadPublic[] {
  const byId = new Map(items.map((item) => [item.id, item]));
  const reordered = ids.flatMap((id) => {
    const item = byId.get(id);
    return item ? [item] : [];
  });
  return [...reordered, ...items.filter((item) => !ids.includes(item.id))];
}

function removeFromAdmin(admin: PropiedadesAdminState, id: string): PropiedadesAdminState {
  const items = admin.items.filter((item) => item.id !== id);
  const count = admin.count - (admin.items.length - items.length);
  // Si se borró lo último de la última página, se retrocede a la anterior.
  const lastPage = Math.max(1, Math.ceil(count / adminPageSize(admin.query)));
  const query = { ...admin.query, page: Math.min(admin.query.page, lastPage) };
  return { ...admin, items, count, query, loading: true };
}

function upsert(items: PropiedadPublic[], item: PropiedadPublic): PropiedadPublic[] {
  const index = items.findIndex((existing) => existing.id === item.id);
  if (index === -1) {
    return [...items, item];
  }
  const next = [...items];
  next[index] = item;
  return next;
}

export const propiedadesReducer = createReducer(
  initialState,

  on(PropiedadesActions.load, (state) => ({ ...state, loading: true, error: null })),
  on(PropiedadesActions.loadSuccess, (state, { items, count }) => ({
    ...state,
    items,
    count,
    loading: false,
  })),
  on(PropiedadesActions.loadFailure, (state, { error }) => ({ ...state, loading: false, error })),

  on(PropiedadesActions.adminLoad, (state) => requestAdmin(state)),
  // Cualquier cambio de filtro u orden vuelve a la página 1, salvo que se pida otra.
  on(PropiedadesActions.adminQueryChanged, (state, { changes }) =>
    requestAdmin(state, { ...state.admin.query, page: 1, ...changes }),
  ),
  on(PropiedadesActions.adminFiltersCleared, (state) =>
    requestAdmin(state, { ...initialPropiedadesAdminQuery, orden: state.admin.query.orden }),
  ),
  on(PropiedadesActions.adminLoadSuccess, (state, { items, count }) => ({
    ...state,
    admin: { ...state.admin, items, count, loading: false },
  })),
  on(PropiedadesActions.adminLoadFailure, (state, { error }) => ({
    ...state,
    admin: { ...state.admin, items: [], count: 0, loading: false, error },
  })),

  on(PropiedadesActions.loadOne, (state) => ({ ...state, loading: true, error: null })),
  on(PropiedadesActions.loadOneSuccess, (state, { item }) => ({
    ...state,
    selected: item,
    items: upsert(state.items, item),
    loading: false,
  })),
  on(PropiedadesActions.loadOneFailure, (state, { error }) => ({ ...state, loading: false, error })),

  on(PropiedadesActions.create, (state) => ({ ...state, loading: true, error: null })),
  on(PropiedadesActions.createSuccess, (state, { item }) => ({
    ...state,
    items: upsert(state.items, item),
    selected: item,
    loading: false,
  })),
  on(PropiedadesActions.createFailure, (state, { error }) => ({ ...state, loading: false, error })),

  on(PropiedadesActions.createConToken, (state) => ({ ...state, loading: true, error: null })),
  on(PropiedadesActions.createConTokenSuccess, (state, { item }) => ({
    ...state,
    items: upsert(state.items, item),
    selected: item,
    loading: false,
  })),
  on(PropiedadesActions.createConTokenFailure, (state, { error }) => ({
    ...state,
    loading: false,
    error,
  })),

  on(PropiedadesActions.update, (state) => ({ ...state, loading: true, error: null })),
  on(PropiedadesActions.updateSuccess, (state, { item }) => ({
    ...state,
    items: upsert(state.items, item),
    selected: item,
    loading: false,
  })),
  on(PropiedadesActions.updateFailure, (state, { error }) => ({ ...state, loading: false, error })),

  on(PropiedadesActions.remove, (state) => ({ ...state, loading: true, error: null })),
  on(PropiedadesActions.removeSuccess, (state, { id }) => ({
    ...state,
    items: state.items.filter((item) => item.id !== id),
    selected: state.selected?.id === id ? null : state.selected,
    loading: false,
    admin: removeFromAdmin(state.admin, id),
  })),
  on(PropiedadesActions.removeFailure, (state, { error }) => ({ ...state, loading: false, error })),

  on(PropiedadesActions.addFotoSuccess, (state, { item }) => ({
    ...state,
    items: upsert(state.items, item),
    selected: item,
  })),
  on(PropiedadesActions.addFotoFailure, (state, { error }) => ({ ...state, error })),

  on(PropiedadesActions.removeFotoSuccess, (state, { item }) => ({
    ...state,
    items: upsert(state.items, item),
    selected: item,
  })),
  on(PropiedadesActions.removeFotoFailure, (state, { error }) => ({ ...state, error })),

  on(PropiedadesActions.replaceFotoPrincipalSuccess, (state, { item }) => ({
    ...state,
    items: upsert(state.items, item),
    selected: item,
  })),
  on(PropiedadesActions.replaceFotoPrincipalFailure, (state, { error }) => ({ ...state, error })),

  on(PropiedadesActions.setVideoSuccess, (state, { item }) => ({
    ...state,
    items: upsert(state.items, item),
    selected: item,
  })),
  on(PropiedadesActions.setVideoFailure, (state, { error }) => ({ ...state, error })),

  on(PropiedadesActions.removeVideoSuccess, (state, { item }) => ({
    ...state,
    items: upsert(state.items, item),
    selected: item,
  })),
  on(PropiedadesActions.removeVideoFailure, (state, { error }) => ({ ...state, error })),

  // Reordena de inmediato en el cliente (drag & drop debe sentirse instantáneo);
  // reorderSuccess reconcilia con el orden confirmado por el backend.
  on(PropiedadesActions.reorder, (state, { ids }) => ({
    ...state,
    items: reorderByIds(state.items, ids),
    admin: { ...state.admin, items: reorderByIds(state.admin.items, ids) },
    error: null,
  })),
  on(PropiedadesActions.reorderSuccess, (state, { items, count }) => ({
    ...state,
    items,
    count,
    // Si mientras se guardaba se cambió de vista, la respuesta ya no aplica al admin.
    admin: isVistaPortada(state.admin.query) ? { ...state.admin, items, count } : state.admin,
    error: null,
  })),
  // El effect vuelve a pedir el listado para deshacer el cambio optimista.
  on(PropiedadesActions.reorderFailure, (state, { error }) => ({
    ...state,
    error,
    admin: { ...state.admin, loading: true },
  })),
);
