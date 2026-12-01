import { CurrencyPipe, DatePipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  linkedSignal,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { CdkDrag, CdkDragDrop, CdkDragHandle, CdkDropList, moveItemInArray } from '@angular/cdk/drag-drop';
import { RouterLink } from '@angular/router';
import { NgSelectModule } from '@ng-select/ng-select';
import { Store } from '@ngrx/store';
import { Subject, debounceTime } from 'rxjs';
import { PropiedadPublic } from '../../../../../client';
import { TipoInmueble } from '../../../../store/Propiedades/propiedad-form.model';
import {
  PropiedadesAdminOrden,
  PropiedadesAdminQuery,
  adminPageSize,
  countAdminFilters,
  initialPropiedadesAdminQuery,
  isVistaPortada,
} from '../../../../store/Propiedades/propiedades-admin-query.model';
import { PropiedadesActions } from '../../../../store/Propiedades/propiedades.actions';
import {
  selectPropiedadesAdminCount,
  selectPropiedadesAdminError,
  selectPropiedadesAdminItems,
  selectPropiedadesAdminLoading,
  selectPropiedadesAdminQuery,
  selectPropiedadesError,
} from '../../../../store/Propiedades/propiedades.selectors';

const DESTACADAS_COUNT = 4;
const DEBOUNCE_MS = 350;

@Component({
  selector: 'app-propiedades-list',
  standalone: true,
  imports: [RouterLink, CurrencyPipe, DatePipe, FormsModule, NgSelectModule, CdkDropList, CdkDrag, CdkDragHandle],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './propiedades-list.component.html',
  styleUrl: './propiedades-list.component.scss',
})
export class PropiedadesListComponent implements OnInit {
  private readonly store = inject(Store);

  protected readonly destacadasCount = DESTACADAS_COUNT;
  protected readonly items = this.store.selectSignal(selectPropiedadesAdminItems);
  protected readonly count = this.store.selectSignal(selectPropiedadesAdminCount);
  protected readonly query = this.store.selectSignal(selectPropiedadesAdminQuery);
  protected readonly loading = this.store.selectSignal(selectPropiedadesAdminLoading);
  private readonly loadError = this.store.selectSignal(selectPropiedadesAdminError);
  private readonly actionError = this.store.selectSignal(selectPropiedadesError);
  protected readonly error = computed(() => this.loadError() ?? this.actionError());

  protected readonly ordenOptions: { value: PropiedadesAdminOrden; label: string }[] = [
    { value: 'recientes', label: 'Más recientes primero' },
    { value: 'antiguas', label: 'Más antiguas primero' },
    { value: 'precio-desc', label: 'Precio: mayor a menor' },
    { value: 'precio-asc', label: 'Precio: menor a mayor' },
    { value: 'portada', label: 'Orden de portada' },
  ];

  protected readonly tipoOptions = [
    { value: 'venta', label: 'Venta' },
    { value: 'arriendo', label: 'Arriendo' },
    { value: 'oferta', label: 'Oferta' },
  ];

  protected readonly tipoInmuebleOptions: { value: TipoInmueble; label: string }[] = [
    { value: 'casa', label: 'Casa' },
    { value: 'apartamento', label: 'Apartamento' },
    { value: 'apartaestudio', label: 'Apartaestudio' },
    { value: 'finca', label: 'Finca' },
    { value: 'local', label: 'Local' },
    { value: 'oficina', label: 'Oficina' },
    { value: 'lote', label: 'Lote' },
  ];

  // Lo que se está escribiendo; se envía al store tras una pausa.
  protected readonly busqueda = linkedSignal(() => this.query().q);
  protected readonly precioMin = linkedSignal(() => this.query().precioMin);
  protected readonly precioMax = linkedSignal(() => this.query().precioMax);

  protected readonly filtersOpen = signal(false);
  protected readonly activeFilters = computed(() => countAdminFilters(this.query()));
  // En móvil el buscador siempre está a la vista: el botón "Filtros" solo cuenta los ocultos.
  protected readonly collapsedFilters = computed(
    () => this.activeFilters() - (this.query().q.trim() ? 1 : 0),
  );
  protected readonly rangoInvalido = computed(() => {
    const { precioMin, precioMax } = this.query();
    return precioMin !== null && precioMax !== null && precioMin > precioMax;
  });
  protected readonly totalPages = computed(() =>
    Math.max(1, Math.ceil(this.count() / adminPageSize(this.query()))),
  );
  protected readonly vistaPortada = computed(() => isVistaPortada(this.query()));
  // Mientras carga, en pantalla siguen los items de la vista anterior: ni se marcan como
  // portada ni se pueden arrastrar.
  protected readonly portadaLista = computed(
    () => this.vistaPortada() && this.query().page === 1 && !this.loading(),
  );
  protected readonly canDrag = computed(() => this.portadaLista() && this.items().length > 1);

  private pending: Partial<PropiedadesAdminQuery> = {};
  private readonly typing$ = new Subject<void>();

  constructor() {
    this.typing$.pipe(debounceTime(DEBOUNCE_MS), takeUntilDestroyed()).subscribe(() => this.apply({}));
  }

  ngOnInit(): void {
    // La consulta vive en el store: al volver de editar se conservan filtros y página.
    this.store.dispatch(PropiedadesActions.adminLoad());
  }

  protected onBusquedaInput(event: Event): void {
    const q = (event.target as HTMLInputElement).value;
    this.busqueda.set(q);
    this.schedule({ q });
  }

  protected onPrecioInput(campo: 'precioMin' | 'precioMax', event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    const parsed = value === '' || Number(value) < 0 ? null : Number(value);
    this[campo].set(parsed);
    this.schedule({ [campo]: parsed });
  }

  // Aplica el cambio junto con lo que se estaba escribiendo y aún no se había enviado.
  protected apply(changes: Partial<PropiedadesAdminQuery>): void {
    const merged = { ...this.pending, ...changes };
    this.pending = {};
    const current = this.query();
    const keys = Object.keys(merged) as (keyof PropiedadesAdminQuery)[];
    if (keys.some((key) => merged[key] !== current[key])) {
      this.store.dispatch(PropiedadesActions.adminQueryChanged({ changes: merged }));
    }
  }

  protected clearFilters(): void {
    this.pending = {};
    this.busqueda.set('');
    this.precioMin.set(null);
    this.precioMax.set(null);
    this.store.dispatch(PropiedadesActions.adminFiltersCleared());
  }

  protected verPortada(): void {
    this.pending = {};
    this.store.dispatch(
      PropiedadesActions.adminQueryChanged({
        changes: { ...initialPropiedadesAdminQuery, orden: 'portada' },
      }),
    );
  }

  protected onDelete(id: string): void {
    if (!confirm('¿Eliminar esta propiedad? Esta acción no se puede deshacer.')) return;
    this.store.dispatch(PropiedadesActions.remove({ id }));
  }

  protected onDrop(event: CdkDragDrop<PropiedadPublic[]>): void {
    if (!this.canDrag() || event.previousIndex === event.currentIndex) return;

    const reordered = [...this.items()];
    moveItemInArray(reordered, event.previousIndex, event.currentIndex);
    this.store.dispatch(PropiedadesActions.reorder({ ids: reordered.map((item) => item.id) }));
  }

  private schedule(changes: Partial<PropiedadesAdminQuery>): void {
    this.pending = { ...this.pending, ...changes };
    this.typing$.next();
  }
}
