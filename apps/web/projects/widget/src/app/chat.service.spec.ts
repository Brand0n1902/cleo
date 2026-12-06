import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import {
  ChatService,
  Message,
  POLL_INTERVAL_MS,
  readableChatColor,
  secondsLeft,
} from './chat.service';

const API = 'http://cleo.example';
const APPEARANCE = { company_name: 'Cobranzas Demo', assistant_name: 'Clara', chat_color: null };

function message(seq: number, author: Message['author'], text: string): Message {
  return { seq, author, text, created_at: '2026-12-04T10:00:00Z' };
}

/** A JWT-shaped string with the given `exp` (the widget never verifies it). */
function token(exp: number): string {
  const payload = btoa(JSON.stringify({ exp })).replace(/=+$/, '');
  return `header.${payload}.signature`;
}

/** Lets pending promise continuations run (the service awaits between requests). */
const flush = () => new Promise((resolve) => setTimeout(resolve));

describe('readableChatColor', () => {
  it('keeps a color where white text is readable', () => {
    expect(readableChatColor('#0F766E')).toBe('#0F766E');
  });

  it("falls back to Cléo's blue for light, invalid or missing colors", () => {
    expect(readableChatColor('#FDE68A')).toBeNull();
    expect(readableChatColor('red')).toBeNull();
    expect(readableChatColor(null)).toBeNull();
  });
});

describe('secondsLeft', () => {
  it('reads the expiration of a token', () => {
    expect(secondsLeft(token(1_000), 900_000)).toBe(100);
  });

  it('treats a malformed token as expired', () => {
    expect(secondsLeft('not-a-token')).toBe(0);
  });
});

describe('ChatService', () => {
  let chat: ChatService;
  let http: HttpTestingController;

  beforeEach(() => {
    localStorage.clear();
    delete window.cleoGetToken;
    TestBed.configureTestingModule({
      providers: [ChatService, provideHttpClient(), provideHttpClientTesting()],
    });
    chat = TestBed.inject(ChatService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    vi.useRealTimers();
    http.verify();
  });

  function start(): void {
    chat.init('cobranzas-demo', `${API}/`);
    http.expectOne(`${API}/api/chat/cobranzas-demo/appearance`).flush(APPEARANCE);
  }

  async function sendFirstMessage(text = '¿Cómo pago?'): Promise<boolean> {
    const sent = chat.send(text);
    await flush();
    http.expectOne(`${API}/api/chat/cobranzas-demo/threads`).flush({ thread_id: 't-1' });
    await flush();
    const post = http.expectOne(`${API}/api/chat/threads/t-1/messages`);
    expect(post.request.body.text).toBe(text);
    post.flush({ messages: [message(1, 'CUSTOMER', text), message(2, 'BOT', 'Así se paga.')] });
    return sent;
  }

  it('loads the appearance of the company', async () => {
    start();
    await flush();

    expect(chat.companyName()).toBe('Cobranzas Demo');
    expect(chat.appearanceFailed()).toBe(false);
  });

  it('marks the appearance as failed when the API is down', async () => {
    chat.init('cobranzas-demo', API);
    http
      .expectOne(`${API}/api/chat/cobranzas-demo/appearance`)
      .flush(null, { status: 503, statusText: 'Unavailable' });
    await flush();

    expect(chat.appearanceFailed()).toBe(true);
  });

  it('creates the thread with the first message and keeps its id', async () => {
    start();

    expect(await sendFirstMessage()).toBe(true);
    expect(chat.entries().map((e) => e.author)).toEqual(['CUSTOMER', 'BOT']);
    expect(localStorage.getItem('cleo:thread:cobranzas-demo')).toBe('t-1');
  });

  it('shows the customer message right away and keeps it once after the answer', async () => {
    start();
    const sent = chat.send('¿Cómo pago?');

    expect(chat.entries()).toEqual([
      { seq: null, author: 'CUSTOMER', text: '¿Cómo pago?', pending: true },
    ]);
    await flush();
    http.expectOne(`${API}/api/chat/cobranzas-demo/threads`).flush({ thread_id: 't-1' });
    await flush();
    http
      .expectOne(`${API}/api/chat/threads/t-1/messages`)
      .flush({ messages: [message(1, 'CUSTOMER', '¿Cómo pago?'), message(2, 'BOT', 'Así.')] });

    expect(await sent).toBe(true);
    expect(chat.entries().map((e) => [e.seq, e.author, e.pending])).toEqual([
      [1, 'CUSTOMER', undefined],
      [2, 'BOT', undefined],
    ]);
  });

  it('keeps the text and explains the problem when sending fails', async () => {
    start();
    await flush();
    const sent = chat.send('Hola');
    await flush();
    http
      .expectOne(`${API}/api/chat/cobranzas-demo/threads`)
      .flush(null, { status: 500, statusText: 'Error' });

    expect(await sent).toBe(false);
    expect(chat.entries()).toEqual([]);
    expect(chat.error()).toContain('No pudimos enviar tu mensaje.');
    expect(chat.error()).toContain('otros canales de atención de Cobranzas Demo');
    expect(chat.sending()).toBe(false);
  });

  it('polls every 3 s only while the panel is open, without duplicates', async () => {
    start();
    await sendFirstMessage();
    await flush();
    vi.useFakeTimers();

    chat.open();
    vi.advanceTimersByTime(POLL_INTERVAL_MS);
    const poll = http.expectOne((r) => r.url === `${API}/api/chat/threads/t-1/messages`);
    expect(poll.request.params.get('after_seq')).toBe('2');
    poll.flush({
      mode: 'ADVISOR',
      messages: [message(2, 'BOT', 'Así se paga.'), message(3, 'ADVISOR', 'Hola, soy Lucía.')],
    });
    await vi.waitFor(() => expect(chat.entries()).toHaveLength(3));
    expect(chat.mode()).toBe('ADVISOR');
    expect(chat.canHandoff()).toBe(false);

    chat.close();
    vi.advanceTimersByTime(POLL_INTERVAL_MS * 3);
    http.expectNone(`${API}/api/chat/threads/t-1/messages?after_seq=3`);
  });

  it('does not skip an advisor message written just before the customer one', async () => {
    start();
    await sendFirstMessage();
    await flush();
    // The advisor wrote seq 3 right before the customer sent seq 4 (answered by seq 5).
    const sent = chat.send('¿Sigues ahí?');
    await flush();
    http
      .expectOne(`${API}/api/chat/threads/t-1/messages`)
      .flush({ messages: [message(4, 'CUSTOMER', '¿Sigues ahí?'), message(5, 'BOT', 'Sí.')] });
    await sent;
    vi.useFakeTimers();

    chat.open();
    vi.advanceTimersByTime(POLL_INTERVAL_MS);
    const poll = http.expectOne((r) => r.url === `${API}/api/chat/threads/t-1/messages`);
    expect(poll.request.params.get('after_seq')).toBe('2');
    poll.flush({ mode: 'ADVISOR', messages: [message(3, 'ADVISOR', 'Hola, soy Lucía.')] });
    await vi.waitFor(() => expect(chat.entries()).toHaveLength(5));

    expect(chat.entries().map((e) => e.seq)).toEqual([1, 2, 3, 4, 5]);
    chat.close();
  });

  it('lists the company channels when the API fails', async () => {
    chat.init('cobranzas-demo', API);
    http
      .expectOne(`${API}/api/chat/cobranzas-demo/appearance`)
      .flush({ ...APPEARANCE, phone: '01 555 0199', whatsapp: '900 000 199', email: '' });
    await flush();
    const sent = chat.send('Hola');
    await flush();
    http
      .expectOne(`${API}/api/chat/cobranzas-demo/threads`)
      .flush(null, { status: 500, statusText: 'Error' });
    await sent;

    expect(chat.error()).toContain('por teléfono 01 555 0199, WhatsApp 900 000 199.');
  });

  it('shows the saved conversation after a reload', async () => {
    localStorage.setItem('cleo:thread:cobranzas-demo', 't-9');
    start();

    chat.open();
    http.expectOne(`${API}/api/chat/threads/t-9/messages?after_seq=0`).flush({
      mode: 'BOT',
      messages: [message(1, 'CUSTOMER', 'Hola'), message(2, 'BOT', 'Hola')],
    });
    await flush();
    chat.close();

    expect(chat.entries()).toHaveLength(2);
  });

  it('forgets a saved conversation that no longer exists', async () => {
    localStorage.setItem('cleo:thread:cobranzas-demo', 't-gone');
    start();

    chat.open();
    http
      .expectOne(`${API}/api/chat/threads/t-gone/messages?after_seq=0`)
      .flush(null, { status: 404, statusText: 'Not Found' });
    await flush();
    chat.close();

    expect(localStorage.getItem('cleo:thread:cobranzas-demo')).toBeNull();
  });

  it('starts a new thread after the conversation was closed', async () => {
    localStorage.setItem('cleo:thread:cobranzas-demo', 't-old');
    start();
    chat.open();
    http
      .expectOne(`${API}/api/chat/threads/t-old/messages?after_seq=0`)
      .flush({ mode: 'CLOSED', messages: [message(1, 'SYSTEM', 'La conversación terminó.')] });
    await flush();
    chat.close();

    expect(await sendFirstMessage('Otra consulta')).toBe(true);
    expect(chat.entries().map((e) => e.text)).toEqual(['Otra consulta', 'Así se paga.']);
  });

  it('shows the handoff answer once, even if the API also stores it', async () => {
    start();
    await sendFirstMessage();
    await flush();

    const handoff = chat.requestHandoff();
    await flush();
    http
      .expectOne(`${API}/api/chat/threads/t-1/handoff`)
      .flush({ kind: 'LIVE', message: 'Un asesor continuará este chat.' });
    await handoff;
    expect(chat.canHandoff()).toBe(false);
    http.expectOne(`${API}/api/chat/threads/t-1/messages?after_seq=2`).flush({
      mode: 'ADVISOR',
      messages: [message(3, 'SYSTEM', 'Un asesor continuará este chat.')],
    });
    await flush();

    const notices = chat.entries().filter((e) => e.author === 'SYSTEM');
    expect(notices).toEqual([
      { seq: 3, author: 'SYSTEM', text: 'Un asesor continuará este chat.' },
    ]);
  });

  it('sends the session token and asks for another one when it expires', async () => {
    let issued = 0;
    window.cleoGetToken = () => {
      issued += 1;
      return Promise.resolve(token(Date.now() / 1000 + (issued === 1 ? 30 : 900)));
    };
    start();
    await sendFirstMessage();

    const sent = chat.send('Mis deudas');
    await flush();
    const post = http.expectOne(`${API}/api/chat/threads/t-1/messages`);
    post.flush({ messages: [] });
    await sent;

    // The first token had 30 s left, so the first message already got a fresh one, and the second
    // message reuses it instead of asking again.
    expect(issued).toBe(2);
    expect(secondsLeft(post.request.body.identity_token)).toBeGreaterThan(60);
  });

  it('works at the PUBLIC level without a token function', async () => {
    start();
    const sent = chat.send('Hola');
    await flush();
    const create = http.expectOne(`${API}/api/chat/cobranzas-demo/threads`);
    expect(create.request.body.identity_token).toBeUndefined();
    create.flush({ thread_id: 't-1' });
    await flush();
    http.expectOne(`${API}/api/chat/threads/t-1/messages`).flush({ messages: [] });

    expect(await sent).toBe(true);
  });

  it('forgets the conversation and the token on Cleo.reset()', async () => {
    window.cleoGetToken = () => token(Date.now() / 1000 + 900);
    start();
    await sendFirstMessage();

    window.dispatchEvent(new Event('cleo:reset'));

    expect(chat.entries()).toEqual([]);
    expect(localStorage.getItem('cleo:thread:cobranzas-demo')).toBeNull();
  });
});
