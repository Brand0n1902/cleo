import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { HandoffItem, InboxPage, InboxTab, OUTCOME_LABELS, elapsed } from './inbox.service';

const TABS: { id: InboxTab; label: string; empty: string }[] = [
  { id: 'waiting', label: 'En espera', empty: 'No hay clientes esperando a un asesor.' },
  { id: 'callbacks', label: 'Por contactar', empty: 'No hay pedidos de contacto.' },
  { id: 'mine', label: 'Míos', empty: 'No estás atendiendo ningún caso.' },
  { id: 'closed_today', label: 'Cerrados hoy', empty: 'Aún no se cerró ningún caso hoy.' },
];

/** Tabs with counters and one row per case: customer, reason, last query and waiting time. */
@Component({
  selector: 'cleo-case-list',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div
      class="flex shrink-0 gap-1 overflow-x-auto border-b border-border px-2"
      role="tablist"
      aria-label="Casos"
    >
      @for (item of tabs; track item.id) {
        <button
          class="flex h-11 shrink-0 items-center gap-1.5 border-b-2 px-2 text-sm font-medium whitespace-nowrap"
          [class]="
            tab() === item.id ? 'border-primary text-text' : 'border-transparent text-text-muted'
          "
          type="button"
          role="tab"
          [attr.aria-selected]="tab() === item.id"
          (click)="tabChange.emit(item.id)"
        >
          {{ item.label }}
          <span
            class="min-w-5 rounded-full px-1.5 text-xs font-semibold"
            [class]="
              page()?.counts?.[item.id]
                ? 'bg-accent-soft text-on-accent-soft'
                : 'bg-surface text-text-muted'
            "
            data-testid="count"
            >{{ page()?.counts?.[item.id] ?? 0 }}</span
          >
        </button>
      }
    </div>

    <div class="min-h-0 flex-1 overflow-y-auto" role="tabpanel">
      @if (error() && !page()) {
        <p class="p-4 text-sm text-danger" role="alert">{{ error() }}</p>
      } @else if (!page()) {
        <p class="p-4 text-sm text-text-muted">Cargando casos…</p>
      } @else {
        @if (error()) {
          <p class="px-4 pt-3 text-xs text-danger" role="alert">{{ error() }}</p>
        }
        <ul>
          @for (item of page()!.items; track item.id) {
            <li class="border-b border-border">
              <button
                class="flex w-full flex-col gap-1 px-4 py-3 text-left hover:bg-surface"
                [class.!bg-accent-soft]="item.id === selectedId()"
                type="button"
                [attr.aria-current]="item.id === selectedId() ? 'true' : null"
                (click)="selected.emit(item.id)"
              >
                <span class="flex items-baseline justify-between gap-2">
                  <span class="truncate font-semibold">{{ item.customer_label }}</span>
                  <span class="shrink-0 text-xs text-text-muted">{{ when(item) }}</span>
                </span>
                <span class="truncate text-sm">{{ item.reason }}</span>
                @if (item.preview) {
                  <span class="truncate text-sm text-text-muted">«{{ item.preview }}»</span>
                }
                @if (item.status === 'CLOSED' || item.status === 'RETURNED') {
                  <span class="text-xs text-text-muted">{{ closedLabel(item) }}</span>
                }
              </button>
            </li>
          } @empty {
            <li class="p-6 text-center text-sm text-text-muted">{{ emptyText() }}</li>
          }
        </ul>
      }
    </div>
  `,
})
export class CaseList {
  readonly page = input<InboxPage | null>(null);
  readonly tab = input.required<InboxTab>();
  readonly selectedId = input<string | null>(null);
  readonly error = input<string | null>(null);
  /** Current time in ms, refreshed by the page on every poll. */
  readonly now = input.required<number>();
  readonly tabChange = output<InboxTab>();
  readonly selected = output<string>();

  protected readonly tabs = TABS;

  protected emptyText(): string {
    return TABS.find((item) => item.id === this.tab())?.empty ?? '';
  }

  protected when(item: HandoffItem): string {
    if (item.ended_at) return new Date(item.ended_at).toLocaleTimeString('es-PE', SHORT_TIME);
    if (item.taken_at) return `en atención ${elapsed(item.taken_at, this.now())}`;
    return elapsed(item.created_at, this.now());
  }

  protected closedLabel(item: HandoffItem): string {
    const who = item.advisor_name ? ` · ${item.advisor_name}` : '';
    if (item.status === 'RETURNED') return `Devuelto a Cléo${who}`;
    return `${item.outcome ? OUTCOME_LABELS[item.outcome] : 'Cerrado'}${who}`;
  }
}

const SHORT_TIME: Intl.DateTimeFormatOptions = { hour: '2-digit', minute: '2-digit' };
