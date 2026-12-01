import { createFeatureSelector, createSelector } from '@ngrx/store';
import { PropiedadesState } from './propiedades.reducer';

export const selectPropiedadesState = createFeatureSelector<PropiedadesState>('propiedades');

export const selectPropiedadesItems = createSelector(selectPropiedadesState, (s) => s.items);
export const selectPropiedadesCount = createSelector(selectPropiedadesState, (s) => s.count);
export const selectPropiedadesLoading = createSelector(selectPropiedadesState, (s) => s.loading);
export const selectPropiedadesError = createSelector(selectPropiedadesState, (s) => s.error);
export const selectPropiedadSelected = createSelector(selectPropiedadesState, (s) => s.selected);

export const selectPropiedadesAdmin = createSelector(selectPropiedadesState, (s) => s.admin);
export const selectPropiedadesAdminItems = createSelector(selectPropiedadesAdmin, (a) => a.items);
export const selectPropiedadesAdminCount = createSelector(selectPropiedadesAdmin, (a) => a.count);
export const selectPropiedadesAdminQuery = createSelector(selectPropiedadesAdmin, (a) => a.query);
export const selectPropiedadesAdminLoading = createSelector(selectPropiedadesAdmin, (a) => a.loading);
export const selectPropiedadesAdminError = createSelector(selectPropiedadesAdmin, (a) => a.error);
