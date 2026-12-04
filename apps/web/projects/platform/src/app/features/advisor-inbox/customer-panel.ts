import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { Icon } from '../../shared/ui/icon';
import { CustomerCard, Debt } from './inbox.service';

const DEBT_STATUS: Record<Debt['status'], { label: string; color: string }> = {
  OVERDUE: { label: 'Vencida', color: 'text-warning' },
  IN_AGREEMENT: { label: 'En acuerdo', color: 'text-success' },
  PAID: { label: 'Pagada', color: 'text-success' },
  JUDICIAL: { label: 'Judicial', color: 'text-danger' },
};

const CURRENCY: Record<string, string> = { PEN: 'S/', USD: 'US$' };

/** The customer's data read now from the company's API: debts, active campaigns and CNA. */
@Component({
  selector: 'cleo-customer-panel',
  imports: [Icon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <header class="flex shrink-0 items-center gap-2 border-b border-border px-2 py-2 xl:px-4">
      <button
        class="flex h-11 w-11 items-center justify-center rounded-[10px] text-text-muted hover:bg-surface xl:hidden"
        type="button"
        aria-label="Volver a la conversación"
        (click)="back.emit()"
      >
        <cleo-icon name="chevronLeft" />
      </button>
      <h2 class="flex-1 font-semibold">Ficha del cliente</h2>
      @if (card()) {
        <button
          class="h-11 rounded-[10px] px-3 text-sm font-medium text-link hover:bg-surface"
          type="button"
          (click)="reload.emit()"
        >
          Actualizar
        </button>
      }
    </header>

    <div class="min-h-0 flex-1 space-y-4 overflow-y-auto p-4">
      @if (error()) {
        <p class="text-sm text-danger" role="alert">{{ error() }}</p>
      } @else if (loading()) {
        <p class="text-sm text-text-muted">Consultando los datos del cliente…</p>
      } @else if (card(); as current) {
        <p class="font-semibold">{{ current.customer_label }}</p>
        @if (!current.has_session) {
          <p class="rounded-xl bg-surface p-4 text-sm text-text-muted">
            El visitante no inició sesión en la web de la empresa, así que no hay datos del cliente.
            Pídele que inicie sesión si necesitas ver su deuda.
          </p>
        } @else if (!current.available) {
          <p class="rounded-xl bg-surface p-4 text-sm text-warning" role="alert">
            {{ current.notice }}
          </p>
        } @else {
          <section>
            <h3 class="mb-2 text-xs font-semibold text-text-muted uppercase">Deudas</h3>
            @for (debt of current.debts; track debt.id) {
              <article class="mb-3 rounded-xl border border-border p-4">
                <div class="flex items-baseline justify-between gap-2">
                  <p class="text-sm font-semibold">{{ debt.origin_entity }}</p>
                  <p class="text-xs font-semibold" [class]="status(debt).color">
                    {{ status(debt).label }}
                  </p>
                </div>
                <p class="mt-1 text-[28px] leading-9 font-semibold tabular-nums">
                  {{ money(debt.currency, debt.pending_amount) }}
                </p>
                <p class="text-xs text-text-muted">
                  Pendiente · total {{ money(debt.currency, debt.total_amount) }}
                </p>
                @if (debt.campaigns.length) {
                  <ul class="mt-3 space-y-2">
                    @for (campaign of debt.campaigns; track campaign.id) {
                      <li class="rounded-[10px] bg-accent-soft p-3 text-sm text-on-accent-soft">
                        <p class="font-semibold">{{ campaign.description }}</p>
                        <p class="tabular-nums">
                          Paga {{ money(campaign.currency, campaign.discounted_amount) }} · hasta
                          {{ campaign.max_installments }} cuotas · vence
                          {{ date(campaign.valid_until) }}
                        </p>
                      </li>
                    }
                  </ul>
                } @else {
                  <p class="mt-3 text-sm text-text-muted">Sin campañas vigentes.</p>
                }
              </article>
            } @empty {
              <p class="text-sm text-text-muted">El cliente no tiene deudas registradas.</p>
            }
          </section>

          <section>
            <h3 class="mb-2 text-xs font-semibold text-text-muted uppercase">
              Constancia de no adeudo
            </h3>
            @if (current.cna?.kind) {
              <p class="text-sm">
                {{ current.cna!.kind === 'ORIGINAL' ? 'Original' : 'Duplicado' }}
                @if (current.cna!.delivery_channel) {
                  · se entrega por {{ current.cna!.delivery_channel }}
                }
              </p>
              <ol class="mt-2 space-y-1 text-sm">
                @for (stage of current.cna!.stages; track stage.name) {
                  <li class="flex items-center gap-2" [class.text-text-muted]="!stage.reached_at">
                    <cleo-icon [name]="stage.reached_at ? 'check' : 'circle'" [size]="16" />
                    {{ stage.name }}
                    @if (stage.reached_at) {
                      <span class="text-text-muted">({{ date(stage.reached_at) }})</span>
                    }
                  </li>
                }
              </ol>
            } @else {
              <p class="text-sm text-text-muted">No tiene una constancia en trámite.</p>
            }
          </section>
        }
      } @else {
        <p class="text-sm text-text-muted">Elige un caso para ver los datos del cliente.</p>
      }
    </div>
  `,
})
export class CustomerPanel {
  readonly card = input<CustomerCard | null>(null);
  readonly loading = input(false);
  readonly error = input<string | null>(null);
  readonly back = output<void>();
  readonly reload = output<void>();

  protected status(debt: Debt) {
    return DEBT_STATUS[debt.status];
  }

  /** The amount exactly as the company sent it, with its currency symbol. */
  protected money(currency: string, amount: string): string {
    return `${CURRENCY[currency] ?? currency} ${amount}`;
  }

  protected date(value: string): string {
    return new Date(`${value.slice(0, 10)}T12:00:00`).toLocaleDateString('es-PE');
  }
}
