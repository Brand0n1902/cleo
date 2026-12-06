import { TestBed } from '@angular/core/testing';
import { CaseList } from './case-list';
import { handoff, inboxPage } from './testing';

describe('CaseList', () => {
  async function render(page = inboxPage(), tab = 'waiting') {
    const fixture = TestBed.createComponent(CaseList);
    fixture.componentRef.setInput('page', page);
    fixture.componentRef.setInput('tab', tab);
    fixture.componentRef.setInput('now', Date.now());
    await fixture.whenStable();
    return { fixture, element: fixture.nativeElement as HTMLElement };
  }

  it('shows a counter per tab', async () => {
    const { element } = await render();

    const counts = Array.from(element.querySelectorAll('[data-testid="count"]')).map((c) =>
      c.textContent?.trim(),
    );
    expect(counts).toEqual(['1', '0', '1', '3']);
  });

  it('shows the customer, the reason, the last query and the waiting time', async () => {
    const { element } = await render();

    const row = element.querySelector('li button')!.textContent!;
    expect(row).toContain('Visitante sin sesión');
    expect(row).toContain('El cliente pidió hablar con una persona.');
    expect(row).toContain('«¿Cómo pago mi deuda?»');
    expect(row).toContain('hace 4 min');
  });

  it('emits the chosen case and the chosen tab', async () => {
    const { fixture, element } = await render(inboxPage([handoff({ id: 'h-7' })]));
    const selected = vi.fn();
    const tabChange = vi.fn();
    fixture.componentInstance.selected.subscribe(selected);
    fixture.componentInstance.tabChange.subscribe(tabChange);

    (element.querySelector('li button') as HTMLButtonElement).click();
    (element.querySelectorAll('[role="tab"]')[2] as HTMLButtonElement).click();

    expect(selected).toHaveBeenCalledWith('h-7');
    expect(tabChange).toHaveBeenCalledWith('mine');
  });

  it('explains an empty tab', async () => {
    const { element } = await render(inboxPage([]), 'callbacks');

    expect(element.textContent).toContain('No hay pedidos de contacto.');
  });
});
