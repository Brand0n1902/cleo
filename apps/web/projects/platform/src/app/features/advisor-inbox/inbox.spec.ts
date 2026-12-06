import { HttpErrorResponse } from '@angular/common/http';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { AuthService } from '../../core/auth.service';
import { AdvisorInbox } from './inbox';
import { InboxService } from './inbox.service';
import { caseDetail, handoff, inboxPage } from './testing';

describe('AdvisorInbox', () => {
  let service: Record<string, ReturnType<typeof vi.fn>>;

  beforeEach(async () => {
    service = {
      list: vi.fn().mockResolvedValue(inboxPage()),
      detail: vi.fn().mockResolvedValue(caseDetail()),
      customer: vi.fn().mockResolvedValue({
        has_session: false,
        customer_label: 'Visitante sin sesión',
        available: true,
        notice: null,
        debts: [],
        cna: null,
      }),
      take: vi.fn().mockResolvedValue(handoff({ status: 'TAKEN', advisor_id: 'me' })),
      setAvailability: vi.fn().mockResolvedValue({ is_available: false }),
    };
    await TestBed.configureTestingModule({
      imports: [AdvisorInbox],
      providers: [
        { provide: InboxService, useValue: service },
        { provide: AuthService, useValue: { me: signal({ id: 'me' }) } },
      ],
    }).compileComponents();
  });

  async function render() {
    const fixture = TestBed.createComponent(AdvisorInbox);
    await fixture.whenStable();
    fixture.detectChanges();
    await fixture.whenStable();
    return { fixture, element: fixture.nativeElement as HTMLElement };
  }

  const button = (element: HTMLElement, text: string) =>
    Array.from(element.querySelectorAll('button')).find((b) => b.textContent?.trim() === text)!;

  it('opens a case, takes it and refreshes the case and the list', async () => {
    const { fixture, element } = await render();

    (element.querySelector('li button') as HTMLButtonElement).click();
    await fixture.whenStable();
    service['detail'].mockResolvedValue(caseDetail({ status: 'TAKEN', advisor_id: 'me' }));
    button(element, 'Tomar caso').click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(service['take']).toHaveBeenCalledWith('h-1');
    expect(service['list']).toHaveBeenCalledTimes(2);
    expect(element.querySelector('textarea')).not.toBeNull();
  });

  it('shows that another advisor took the case', async () => {
    service['take'].mockRejectedValue(
      new HttpErrorResponse({ status: 409, error: { detail: 'Otro asesor ya tomó este caso.' } }),
    );
    const { fixture, element } = await render();

    (element.querySelector('li button') as HTMLButtonElement).click();
    await fixture.whenStable();
    button(element, 'Tomar caso').click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(element.querySelector('[role="alert"]')?.textContent).toContain(
      'Otro asesor ya tomó este caso.',
    );
  });

  it('switches availability from the header', async () => {
    const { fixture, element } = await render();
    const toggle = element.querySelector('[role="switch"]') as HTMLButtonElement;
    expect(toggle.textContent).toContain('Disponible');

    toggle.click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(service['setAvailability']).toHaveBeenCalledWith(false);
    expect(toggle.textContent).toContain('No disponible');
    expect(toggle.getAttribute('aria-checked')).toBe('false');
  });
});
