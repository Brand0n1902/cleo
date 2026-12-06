import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ChatWidget } from './chat-widget';
import { ChatEntry, ChatService } from './chat.service';

function fakeChat() {
  const isOpen = signal(false);
  return {
    appearance: signal({
      company_name: 'Cobranzas Demo',
      assistant_name: 'Clara',
      chat_color: '#0F766E',
    }),
    appearanceFailed: signal(false),
    entries: signal<ChatEntry[]>([]),
    isOpen,
    sending: signal(false),
    error: signal<string | null>(null),
    companyName: signal('Cobranzas Demo'),
    chatColor: signal<string | null>('#0F766E'),
    canHandoff: signal(true),
    init: vi.fn(),
    open: vi.fn(() => isOpen.set(true)),
    close: vi.fn(() => isOpen.set(false)),
    send: vi.fn(),
    requestHandoff: vi.fn(),
    loadAppearance: vi.fn(),
  };
}

describe('ChatWidget', () => {
  let chat: ReturnType<typeof fakeChat>;
  let fixture: ComponentFixture<ChatWidget>;
  let root: ShadowRoot;

  beforeEach(async () => {
    chat = fakeChat();
    TestBed.overrideComponent(ChatWidget, {
      set: { providers: [{ provide: ChatService, useValue: chat }] },
    });
    fixture = TestBed.createComponent(ChatWidget);
    fixture.componentRef.setInput('tenant', 'cobranzas-demo');
    fixture.componentRef.setInput('apiBase', 'http://cleo.example');
    await fixture.whenStable();
    root = (fixture.nativeElement as HTMLElement).shadowRoot!;
  });

  const query = <T extends Element = HTMLElement>(selector: string) =>
    root.querySelector<T & Element>(selector);
  const button = (name: string) =>
    Array.from(root.querySelectorAll('button')).find(
      (b) => b.getAttribute('aria-label') === name || b.textContent?.trim() === name,
    );

  async function openPanel(): Promise<void> {
    query('button[aria-haspopup="dialog"]')!.click();
    await fixture.whenStable();
  }

  async function type(text: string): Promise<HTMLTextAreaElement> {
    const input = query<HTMLTextAreaElement>('textarea')!;
    input.value = text;
    input.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    return input;
  }

  it('starts the chat for its tenant and names the company on the launcher', () => {
    expect(chat.init).toHaveBeenCalledWith('cobranzas-demo', 'http://cleo.example');
    expect(query('button')!.getAttribute('aria-label')).toBe('Abrir el chat de Cobranzas Demo');
  });

  it('opens the panel with the assistant and company names, and closes it with Escape', async () => {
    await openPanel();

    expect(query('#cleo-title')!.textContent).toContain('Clara');
    expect(query('header')!.textContent).toContain('Cobranzas Demo');
    expect(root.textContent).toContain('el asistente de Cobranzas Demo');
    expect(root.textContent).toContain('con Cléo');
    expect(root.activeElement).toBe(query('textarea'));

    query('[role="dialog"]')!.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    await fixture.whenStable();

    expect(chat.close).toHaveBeenCalled();
    expect(query('[role="dialog"]')).toBeNull();
    expect(root.activeElement).toBe(query('button[aria-haspopup="dialog"]'));
  });

  it("uses the company's color", () => {
    const container = query('div')!;
    expect(container.getAttribute('style')).toContain('#0F766E');
  });

  it('labels the advisor bubble and tells it apart from Cléo', async () => {
    chat.entries.set([
      { seq: 1, author: 'BOT', text: 'Te paso con una persona.' },
      { seq: 2, author: 'ADVISOR', text: 'Hola, te ayudo.', advisor_name: 'Lucía' },
    ]);
    await openPanel();

    const advisor = query('[data-author="advisor"]')!;
    expect(advisor.textContent).toContain('Asesor · Lucía');
    expect(advisor.className).toContain('bg-accent-soft');
    expect(query('[role="log"]')!.getAttribute('aria-live')).toBe('polite');
  });

  it('sends with Enter and blocks sending while Cléo answers', async () => {
    chat.send.mockResolvedValue(true);
    await openPanel();
    const input = await type('¿Cómo pago?');

    input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter' }));
    await fixture.whenStable();
    expect(chat.send).toHaveBeenCalledWith('¿Cómo pago?');
    expect(input.value).toBe('');

    chat.sending.set(true);
    await type('Otra');
    expect(button('Enviar')!.disabled).toBe(true);
    expect(root.textContent).toContain('Clara está escribiendo…');
  });

  it('shows the customer bubble and the typing notice before the answer, and drops it on failure', async () => {
    let fail!: () => void;
    chat.send.mockImplementation(
      (text: string) =>
        new Promise<boolean>((resolve) => {
          chat.entries.set([{ seq: null, author: 'CUSTOMER', text, pending: true }]);
          chat.sending.set(true);
          fail = () => {
            chat.entries.set([]);
            chat.sending.set(false);
            resolve(false);
          };
        }),
    );
    await openPanel();
    await type('¿Cómo pago?');

    query('form')!.dispatchEvent(new Event('submit'));
    await fixture.whenStable();
    const log = query('[role="log"]')!;
    expect(log.textContent).toContain('¿Cómo pago?');
    expect(log.textContent).toContain('Clara está escribiendo…');

    fail();
    await fixture.whenStable();
    expect(log.textContent).not.toContain('¿Cómo pago?');
    expect(query<HTMLTextAreaElement>('textarea')!.value).toBe('¿Cómo pago?');
  });

  it("splits Cléo's paragraphs into bubbles, but not the advisor's", async () => {
    chat.entries.set([
      { seq: 1, author: 'BOT', text: 'Uno\n\nDos\n\n\nTres' },
      { seq: 2, author: 'ADVISOR', text: 'Hola\n\nte ayudo', advisor_name: 'Lucía' },
    ]);
    await openPanel();

    const bubbles = Array.from(root.querySelectorAll('[data-author="bot"]'));
    expect(bubbles.map((b) => b.textContent?.replace('Clara:', '').trim())).toEqual([
      'Uno',
      'Dos',
      'Tres',
    ]);
    expect(bubbles.map((b) => b.querySelector('.sr-only') !== null)).toEqual([true, false, false]);
    expect(root.querySelectorAll('[data-author="advisor"]').length).toBe(1);
  });

  it('keeps the text when the message could not be sent', async () => {
    chat.send.mockImplementation(async () => {
      chat.error.set('No pudimos enviar tu mensaje. Inténtalo de nuevo en unos minutos.');
      return false;
    });
    await openPanel();
    await type('Hola');

    query('form')!.dispatchEvent(new Event('submit'));
    await fixture.whenStable();

    expect(query<HTMLTextAreaElement>('textarea')!.value).toBe('Hola');
    expect(query('[role="alert"]')!.textContent).toContain('No pudimos enviar tu mensaje.');
  });

  it('asks for a person and hides the option while an advisor attends', async () => {
    await openPanel();
    button('Hablar con una persona')!.click();
    expect(chat.requestHandoff).toHaveBeenCalled();

    chat.canHandoff.set(false);
    await fixture.whenStable();
    expect(button('Hablar con una persona')).toBeUndefined();
  });

  it('keeps Tab inside the open panel', async () => {
    await openPanel();
    const panel = query('[role="dialog"]')!;
    const focusable = Array.from(
      panel.querySelectorAll<HTMLElement>('button:not([disabled]), textarea'),
    );
    focusable[focusable.length - 1].focus();

    const tab = new KeyboardEvent('keydown', { key: 'Tab', cancelable: true });
    panel.dispatchEvent(tab);

    expect(tab.defaultPrevented).toBe(true);
    expect(root.activeElement).toBe(focusable[0]);
  });

  it('offers to retry when the chat is not available', async () => {
    chat.appearanceFailed.set(true);
    await openPanel();

    expect(query('[role="alert"]')!.textContent).toContain('no está disponible');
    button('Reintentar')!.click();
    expect(chat.loadAppearance).toHaveBeenCalled();
  });
});
