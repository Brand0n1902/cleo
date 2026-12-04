import { TestBed } from '@angular/core/testing';
import { CustomerPanel } from './customer-panel';
import { CustomerCard } from './inbox.service';

describe('CustomerPanel', () => {
  async function render(card: CustomerCard) {
    const fixture = TestBed.createComponent(CustomerPanel);
    fixture.componentRef.setInput('card', card);
    await fixture.whenStable();
    return fixture.nativeElement as HTMLElement;
  }

  it('shows each debt with its amount, currency and active campaigns', async () => {
    const element = await render({
      has_session: true,
      customer_label: 'Cliente ···ab12cd',
      available: true,
      notice: null,
      debts: [
        {
          id: 'D-1',
          origin_entity: 'Banco Andino Demo',
          currency: 'PEN',
          status: 'OVERDUE',
          pending_amount: '4850.75',
          total_amount: '4850.75',
          negotiation: 'ONLINE',
          campaigns: [
            {
              id: 'C-1',
              description: '70 % de descuento',
              discount_percent: '70',
              currency: 'PEN',
              discounted_amount: '1455.23',
              max_installments: 6,
              valid_until: '2026-12-31',
            },
          ],
        },
      ],
      cna: { kind: null, stages: [], delivery_channel: null },
    });

    expect(element.textContent).toContain('S/ 4850.75');
    expect(element.textContent).toContain('Vencida');
    expect(element.textContent).toContain('Paga S/ 1455.23');
    expect(element.textContent).toContain('No tiene una constancia en trámite.');
  });

  it("warns without breaking when the company's API is down", async () => {
    const element = await render({
      has_session: true,
      customer_label: 'Cliente ···ab12cd',
      available: false,
      notice: 'No pudimos consultar los datos del cliente. Inténtalo en unos minutos.',
      debts: [],
      cna: null,
    });

    expect(element.querySelector('[role="alert"]')?.textContent).toContain(
      'No pudimos consultar los datos del cliente.',
    );
  });

  it('explains that a visitor without session has no data', async () => {
    const element = await render({
      has_session: false,
      customer_label: 'Visitante sin sesión',
      available: true,
      notice: null,
      debts: [],
      cna: null,
    });

    expect(element.textContent).toContain('no inició sesión');
  });
});
