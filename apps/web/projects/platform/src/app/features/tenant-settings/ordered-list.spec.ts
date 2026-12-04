import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { TenantContext } from '../../core/tenant-context';
import { OrderedList } from './ordered-list';
import { ListConfig, ListItem, TenantSettingsService } from './tenant-settings.service';

const CONFIG: ListConfig = {
  path: 'payment-methods',
  fields: ['name', 'instructions'],
  labels: {
    title: 'Medio de pago',
    body: 'Cómo pagar',
    add: 'Agregar medio de pago',
    empty: 'Aún no tienes medios de pago.',
    added: 'Medio de pago agregado.',
    deleted: 'Medio de pago borrado.',
  },
};

const ITEMS: ListItem[] = [
  { id: 'a', title: 'Banco A', body: 'Agencias' },
  { id: 'b', title: 'Banco B', body: 'App' },
];

describe('OrderedList', () => {
  let service: Record<string, ReturnType<typeof vi.fn>>;

  async function render(items: ListItem[]) {
    service = {
      list: vi.fn().mockResolvedValue(items),
      remove: vi.fn().mockResolvedValue(null),
      reorder: vi
        .fn()
        .mockImplementation(async (_c, ids: string[]) =>
          ids.map((id) => items.find((i) => i.id === id)),
        ),
    };
    await TestBed.configureTestingModule({
      imports: [OrderedList],
      providers: [
        { provide: TenantContext, useValue: { tenantId: signal('t1') } },
        { provide: TenantSettingsService, useValue: service },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(OrderedList);
    fixture.componentRef.setInput('config', CONFIG);
    await settle(fixture);
    return { fixture, element: fixture.nativeElement as HTMLElement };
  }

  async function settle(fixture: ComponentFixture<OrderedList>) {
    await fixture.whenStable();
    fixture.detectChanges();
    await fixture.whenStable();
  }

  function button(element: HTMLElement, text: string): HTMLButtonElement {
    return Array.from(element.querySelectorAll('button')).find((b) =>
      b.textContent?.includes(text),
    )!;
  }

  it('explains the empty list and offers to add one', async () => {
    const { element } = await render([]);

    expect(element.textContent).toContain('Aún no tienes medios de pago.');
    expect(button(element, 'Agregar medio de pago')).toBeTruthy();
  });

  it('asks inline before deleting and deletes only on confirmation', async () => {
    const { fixture, element } = await render(ITEMS);

    button(element, 'Borrar').click();
    await settle(fixture);
    expect(service['remove']).not.toHaveBeenCalled();
    expect(element.textContent).toContain('¿Borrar?');

    button(element, 'Sí, borrar').click();
    await settle(fixture);

    expect(service['remove']).toHaveBeenCalledWith(CONFIG, 'a');
    expect(element.textContent).not.toContain('Banco A');
    expect(element.textContent).toContain('Medio de pago borrado.');
  });

  it('moving an item down sends the whole new order', async () => {
    const { fixture, element } = await render(ITEMS);

    element.querySelector<HTMLButtonElement>('[aria-label="Bajar Banco A"]')!.click();
    await settle(fixture);

    expect(service['reorder']).toHaveBeenCalledWith(CONFIG, ['b', 'a']);
    const titles = Array.from(element.querySelectorAll('li p.font-medium')).map((p) =>
      p.textContent?.trim(),
    );
    expect(titles).toEqual(['Banco B', 'Banco A']);
  });
});
