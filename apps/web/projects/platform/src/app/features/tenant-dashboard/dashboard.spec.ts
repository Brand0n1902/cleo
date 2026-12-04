import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { computed, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { AuthService, Me, Role } from '../../core/auth.service';
import { TenantContext } from '../../core/tenant-context';
import { DashboardData, MonthStats, TenantDashboard, summarize } from './dashboard';

function month(m: string, conversations: number, escalated: number): MonthStats {
  return { month: m, conversations, escalated, resolved_by_cleo: conversations - escalated };
}

const owner: Me = {
  id: 'o1',
  full_name: 'Olivia Paredes Luna',
  email: 'owner@cleo.example',
  tenant: null,
  roles: ['OWNER'],
};

describe('summarize', () => {
  it('compares this month with the previous one', () => {
    const kpis = summarize([month('2026-11', 8, 4), month('2026-12', 10, 2)]);

    expect(kpis.map((k) => [k.value, k.change])).toEqual([
      ['10', '+2 vs. noviembre'],
      ['2', '−2 vs. noviembre'],
      ['8', '+4 vs. noviembre'],
      ['80 %', '+30 pts vs. noviembre'],
    ]);
  });

  it('does not divide by zero when the previous month had no conversations', () => {
    const kpis = summarize([month('2026-11', 0, 0), month('2026-12', 4, 1)]);

    expect(kpis[3]).toEqual({ label: 'Resuelto sin humano', value: '75 %', change: null });
    expect(kpis[0].change).toBe('+4 vs. noviembre');
  });
});

describe('TenantDashboard', () => {
  let http: HttpTestingController;
  let context: TenantContext;

  beforeEach(async () => {
    localStorage.clear();
    const me = signal<Me | null>(owner);
    await TestBed.configureTestingModule({
      imports: [TenantDashboard],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: AuthService,
          useValue: {
            me,
            roles: computed(() => new Set<Role>(me()?.roles ?? [])),
            isOwner: computed(() => true),
          },
        },
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
    context = TestBed.inject(TenantContext);
    context.choose('t1');
  });

  async function render(data: DashboardData): Promise<HTMLElement> {
    const fixture = TestBed.createComponent(TenantDashboard);
    await fixture.whenStable();
    http.expectOne((r) => r.url === '/api/platform/dashboard').flush(data);
    await fixture.whenStable();
    return fixture.nativeElement as HTMLElement;
  }

  it('shows the empty state when there are no conversations yet', async () => {
    const months = ['07', '08', '09', '10', '11', '12'].map((m) => month(`2026-${m}`, 0, 0));
    const element = await render({ timezone: 'America/Lima', months });

    expect(element.textContent).toContain('Cuando tus clientes conversen con Cléo, verás aquí');
    expect(element.querySelector('table')).toBeNull();
  });

  it('shows the tiles, an accessible chart and the data table', async () => {
    const element = await render({
      timezone: 'America/Lima',
      months: [month('2026-11', 8, 4), month('2026-12', 10, 2)],
    });

    expect(element.textContent).toContain('80 %');
    expect(element.querySelector('[role="img"]')?.getAttribute('aria-label')).toContain(
      'diciembre: 10 conversaciones, 2 derivadas',
    );
    expect(element.querySelectorAll('tbody tr').length).toBe(2);
  });

  it('asks again with the new tenant_id when the owner picks another company', async () => {
    const fixture = TestBed.createComponent(TenantDashboard);
    await fixture.whenStable();
    const first = http.expectOne((r) => r.url === '/api/platform/dashboard');
    expect(first.request.params.get('tenant_id')).toBe('t1');
    first.flush({
      timezone: 'America/Lima',
      months: [month('2026-11', 1, 0), month('2026-12', 1, 0)],
    });

    context.choose('t2');
    await fixture.whenStable();

    const second = http.expectOne((r) => r.url === '/api/platform/dashboard');
    expect(second.request.params.get('tenant_id')).toBe('t2');
    expect(second.request.params.get('months')).toBe('6');
  });
});
