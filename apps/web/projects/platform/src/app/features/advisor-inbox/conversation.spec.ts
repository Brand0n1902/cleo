import { TestBed } from '@angular/core/testing';
import { Conversation } from './conversation';
import { caseDetail } from './testing';

describe('Conversation', () => {
  async function render(detail = caseDetail({ status: 'TAKEN', advisor_id: 'me' })) {
    const fixture = TestBed.createComponent(Conversation);
    fixture.componentRef.setInput('detail', detail);
    fixture.componentRef.setInput('myId', 'me');
    await fixture.whenStable();
    return { fixture, element: fixture.nativeElement as HTMLElement };
  }

  it('labels the advisor bubble with the advisor name, apart from Cléo', async () => {
    const { element } = await render();

    expect(element.querySelector('[data-testid="advisor-label"]')?.textContent).toContain(
      'Asesor · Ana',
    );
    expect(element.textContent).toContain('Asistente virtual');
    expect(element.textContent).toContain('El cliente pidió hablar con una persona.');
  });

  it('offers to take a waiting case', async () => {
    const { fixture, element } = await render(caseDetail());
    const take = vi.fn();
    fixture.componentInstance.take.subscribe(take);

    const button = Array.from(element.querySelectorAll('button')).find(
      (b) => b.textContent?.trim() === 'Tomar caso',
    )!;
    button.click();

    expect(take).toHaveBeenCalled();
    expect(element.querySelector('textarea')).toBeNull();
  });

  it('sends with Enter and keeps writing with Shift+Enter', async () => {
    const { fixture, element } = await render();
    const send = vi.fn();
    fixture.componentInstance.send.subscribe(send);
    const textarea = element.querySelector('textarea')!;
    textarea.value = 'Hola, te ayudo con tu pago';
    textarea.dispatchEvent(new Event('input'));

    textarea.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', shiftKey: true }));
    expect(send).not.toHaveBeenCalled();

    textarea.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter' }));
    expect(send).toHaveBeenCalledWith('Hola, te ayudo con tu pago');
  });

  it('closes only after choosing an outcome', async () => {
    const { fixture, element } = await render();
    const closeCase = vi.fn();
    fixture.componentInstance.closeCase.subscribe(closeCase);
    const byText = (text: string) =>
      Array.from(element.querySelectorAll('button')).find((b) => b.textContent?.trim() === text)!;

    byText('Cerrar').click();
    await fixture.whenStable();
    expect(byText('Cerrar caso').disabled).toBe(true);

    const resolved = element.querySelector('input[value="RESOLVED"]') as HTMLInputElement;
    resolved.click();
    await fixture.whenStable();
    byText('Cerrar caso').click();

    expect(closeCase).toHaveBeenCalledWith('RESOLVED');
  });

  it("shows who attends another advisor's case instead of the reply box", async () => {
    const { element } = await render(
      caseDetail({ status: 'TAKEN', advisor_id: 'other', advisor_name: 'Luis Paz' }),
    );

    expect(element.querySelector('textarea')).toBeNull();
    expect(element.textContent).toContain('Lo atiende Luis Paz');
  });
});
