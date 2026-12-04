import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { TenantContext } from '../../core/tenant-context';
import { CompanyApi, IntegrationsService, ToolIntegration } from './integrations.service';
import { TenantIntegrations } from './tenant-integrations';

const API: CompanyApi = {
  visibility: 'PRIVATE',
  method: 'GET',
  url: 'https://api.empresa.example/customers/{customer_ref}/debts',
  auth_type: 'api_key',
  auth_header: 'X-Api-Key',
  timeout_seconds: 5,
  is_enabled: true,
  has_secret: true,
  modified_at: '2026-12-04T10:00:00Z',
};

const NONE: ToolIntegration[] = [
  { tool: 'get_debts', label: 'Deudas del cliente', api: null },
  { tool: 'get_cna_status', label: 'Constancia de no adeudo', api: null },
];

describe('TenantIntegrations', () => {
  let service: Record<string, ReturnType<typeof vi.fn>>;

  async function render(tools: ToolIntegration[]) {
    service = {
      list: vi.fn().mockResolvedValue(tools),
      setEnabled: vi.fn().mockResolvedValue({ ...API, is_enabled: false }),
      remove: vi.fn(),
      template: vi.fn(),
      upload: vi.fn(),
    };
    await TestBed.configureTestingModule({
      imports: [TenantIntegrations],
      providers: [
        { provide: TenantContext, useValue: { tenantId: signal('t1') } },
        { provide: IntegrationsService, useValue: service },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(TenantIntegrations);
    await settle(fixture);
    return { fixture, element: fixture.nativeElement as HTMLElement };
  }

  async function settle(fixture: ComponentFixture<TenantIntegrations>) {
    await fixture.whenStable();
    fixture.detectChanges();
    await fixture.whenStable();
  }

  it('explains to a developer what to do when nothing is configured', async () => {
    const { element } = await render(NONE);

    const empty = element.querySelector('[data-testid="empty-state"]')?.textContent ?? '';
    expect(empty).toContain('Descarga la plantilla');
    expect(empty).toContain('siempre son privadas');
    expect(element.textContent).toContain('Sin configurar');
  });

  it('shows the API without its secret and switches it off', async () => {
    const { fixture, element } = await render([{ ...NONE[0], api: API }, NONE[1]]);

    expect(element.querySelector('[data-testid="empty-state"]')).toBeNull();
    expect(element.textContent).toContain('PRIVADA');
    expect(element.textContent).toContain('Secreto configurado');
    const toggle = element.querySelector<HTMLButtonElement>('[role="switch"]')!;
    expect(toggle.getAttribute('aria-checked')).toBe('true');

    toggle.click();
    await settle(fixture);

    expect(service['setEnabled']).toHaveBeenCalledWith('get_debts', false);
    expect(toggle.getAttribute('aria-checked')).toBe('false');
    expect(element.textContent).toContain('Desactivada');
  });
});
