import { HttpClient, HttpParams } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
} from '@angular/core';
import { errorMessage } from '../../core/auth.service';
import { TenantContext } from '../../core/tenant-context';

export interface MonthStats {
  month: string; // "YYYY-MM"
  conversations: number;
  escalated: number;
  resolved_by_cleo: number;
}

export interface DashboardData {
  timezone: string;
  months: MonthStats[]; // oldest first; the last one is the current month
}

export interface Kpi {
  label: string;
  value: string;
  change: string | null; // null: nothing to compare with
}

const MONTHS = [
  'enero',
  'febrero',
  'marzo',
  'abril',
  'mayo',
  'junio',
  'julio',
  'agosto',
  'septiembre',
  'octubre',
  'noviembre',
  'diciembre',
];

export function monthName(month: string): string {
  return MONTHS[Number(month.slice(5, 7)) - 1];
}

export function shortMonth(month: string): string {
  return monthName(month).slice(0, 3);
}

/** Share resolved without a person, 0–100; null when there were no conversations. */
export function resolvedRate(stats: MonthStats): number | null {
  return stats.conversations
    ? Math.round((stats.resolved_by_cleo / stats.conversations) * 100)
    : null;
}

function signed(value: number, unit = ''): string {
  if (value === 0) return 'Sin cambios';
  return `${value > 0 ? '+' : '−'}${Math.abs(value)}${unit}`;
}

/** The four tiles of the current month, each compared with the previous month. */
export function summarize(months: MonthStats[]): Kpi[] {
  const current = months[months.length - 1];
  const previous = months[months.length - 2];
  const vs = ` vs. ${monthName(previous.month)}`;
  const count = (label: string, key: keyof Omit<MonthStats, 'month'>): Kpi => ({
    label,
    value: String(current[key]),
    change: signed(current[key] - previous[key]) + vs,
  });
  const rate = resolvedRate(current);
  const previousRate = resolvedRate(previous);
  return [
    count('Conversaciones', 'conversations'),
    count('Derivadas a un asesor', 'escalated'),
    count('Resueltas por Cléo', 'resolved_by_cleo'),
    {
      label: 'Resuelto sin humano',
      value: rate === null ? '—' : `${rate} %`,
      change:
        rate === null || previousRate === null ? null : signed(rate - previousRate, ' pts') + vs,
    },
  ];
}

@Component({
  selector: 'cleo-tenant-dashboard',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './dashboard.html',
})
export class TenantDashboard {
  private readonly http = inject(HttpClient);
  private readonly tenant = inject(TenantContext);

  protected readonly data = signal<DashboardData | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly hovered = signal<string | null>(null);

  protected readonly hasTenant = computed(() => this.tenant.tenantId() !== null);
  protected readonly months = computed(() => this.data()?.months ?? []);
  protected readonly isEmpty = computed(() => this.months().every((m) => m.conversations === 0));
  protected readonly kpis = computed(() =>
    this.months().length >= 2 ? summarize(this.months()) : [],
  );
  protected readonly currentMonth = computed(() => {
    const months = this.months();
    return months.length ? monthName(months[months.length - 1].month) : '';
  });
  protected readonly maxConversations = computed(() =>
    Math.max(1, ...this.months().map((m) => m.conversations)),
  );
  protected readonly chartSummary = computed(() =>
    this.months()
      .map(
        (m) => `${monthName(m.month)}: ${m.conversations} conversaciones, ${m.escalated} derivadas`,
      )
      .join('; '),
  );

  protected readonly monthName = monthName;
  protected readonly shortMonth = shortMonth;

  constructor() {
    // Reload whenever the company changes (the owner picks another one in the shell).
    effect(() => {
      // Never show one company's numbers under another's name.
      this.data.set(null);
      if (this.tenant.tenantId()) this.load();
    });
  }

  protected height(value: number): string {
    return `${(value / this.maxConversations()) * 100}%`;
  }

  protected load(): void {
    this.error.set(null);
    const params = this.tenant.withTenant(new HttpParams().set('months', 6));
    this.http.get<DashboardData>('/api/platform/dashboard', { params }).subscribe({
      next: (data) => {
        this.data.set(data);
      },
      error: (error: unknown) => {
        this.error.set(errorMessage(error, 'No pudimos cargar el dashboard.'));
      },
    });
  }
}
