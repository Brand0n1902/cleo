import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { computed, DestroyRef, inject, Injectable, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

// Public chat API contract: openspec/changes/platform-foundation/design.md.
export type Author = 'CUSTOMER' | 'BOT' | 'ADVISOR' | 'SYSTEM';
export type Mode = 'BOT' | 'ADVISOR' | 'CLOSED';

export interface Appearance {
  company_name: string;
  assistant_name: string;
  chat_color: string | null;
  phone?: string;
  whatsapp?: string;
  email?: string;
}

export interface Message {
  seq: number;
  author: Author;
  text: string;
  created_at: string;
  advisor_name?: string | null;
}

/** A message in the panel. Local notices (the handoff answer) have no `seq`. */
export interface ChatEntry {
  seq: number | null;
  author: Author;
  text: string;
  advisor_name?: string | null;
  /** The customer's message shown while it is being sent; replaced by the saved one. */
  pending?: boolean;
}

declare global {
  interface Window {
    /** Defined by the company site when the visitor has a session (docs/arquitectura/widget.md). */
    cleoGetToken?: () => Promise<string | null> | string | null;
  }
}

export const POLL_INTERVAL_MS = 3000;
const TOKEN_RENEW_SECONDS = 60;

/** The company color if white text on it reaches 4.5:1 (WCAG); otherwise null (Cléo's blue). */
export function readableChatColor(color: string | null | undefined): string | null {
  if (!color || !/^#[0-9a-f]{6}$/i.test(color)) {
    return null;
  }
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(color.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  const luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  return 1.05 / (luminance + 0.05) >= 4.5 ? color : null;
}

/** Seconds until the JWT expires. Not a verification: only to know when to ask for another. */
export function secondsLeft(token: string, now = Date.now()): number {
  try {
    const payload = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
    const { exp } = JSON.parse(atob(payload)) as { exp?: number };
    return typeof exp === 'number' ? exp - now / 1000 : 0;
  } catch {
    return 0;
  }
}

function readStorage(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeStorage(key: string, value: string | null): void {
  try {
    if (value === null) {
      localStorage.removeItem(key);
    } else {
      localStorage.setItem(key, value);
    }
  } catch {
    // Private mode or blocked storage: the chat works without continuity.
  }
}

/** State and API calls of one <cleo-chat>. Provided by the component, so one per element. */
@Injectable()
export class ChatService {
  private readonly http = inject(HttpClient);

  readonly appearance = signal<Appearance | null>(null);
  readonly appearanceFailed = signal(false);
  readonly entries = signal<ChatEntry[]>([]);
  readonly mode = signal<Mode>('BOT');
  readonly isOpen = signal(false);
  readonly sending = signal(false);
  readonly handoffRequested = signal(false);
  readonly error = signal<string | null>(null);

  readonly companyName = computed(() => this.appearance()?.company_name ?? '');
  readonly chatColor = computed(() => readableChatColor(this.appearance()?.chat_color));
  readonly canHandoff = computed(
    () => !this.handoffRequested() && this.mode() !== 'ADVISOR' && !this.appearanceFailed(),
  );

  private tenant = '';
  private apiBase = '';
  private threadId: string | null = null;
  private historyLoaded = false;
  private token: string | null = null;
  private timer: ReturnType<typeof setInterval> | null = null;
  private polling = false;

  constructor() {
    const onReset = () => this.reset();
    window.addEventListener('cleo:reset', onReset);
    inject(DestroyRef).onDestroy(() => {
      window.removeEventListener('cleo:reset', onReset);
      this.stopPolling();
    });
  }

  private get storageKey(): string {
    return `cleo:thread:${this.tenant}`;
  }

  init(tenant: string, apiBase: string): void {
    this.tenant = tenant;
    this.apiBase = apiBase.replace(/\/$/, '');
    this.threadId = readStorage(this.storageKey);
    void this.loadAppearance();
  }

  async loadAppearance(): Promise<void> {
    this.appearanceFailed.set(false);
    try {
      const url = `${this.apiBase}/api/chat/${encodeURIComponent(this.tenant)}/appearance`;
      this.appearance.set(await firstValueFrom(this.http.get<Appearance>(url)));
    } catch {
      this.appearanceFailed.set(true);
    }
  }

  open(): void {
    this.isOpen.set(true);
    if (this.threadId && !this.historyLoaded) {
      void this.refresh();
    }
    this.stopPolling();
    this.timer = setInterval(() => void this.refresh(), POLL_INTERVAL_MS);
  }

  close(): void {
    this.isOpen.set(false);
    this.stopPolling();
  }

  /** Sends the customer's text. Returns false if it could not be sent (the caller keeps it). */
  async send(text: string): Promise<boolean> {
    const clean = text.trim();
    if (!clean || this.sending()) {
      return false;
    }
    this.sending.set(true);
    this.error.set(null);
    // Shown right away: the agent can take a few seconds to answer.
    this.entries.update((list) => [
      ...list,
      { seq: null, author: 'CUSTOMER', text: clean, pending: true },
    ]);
    try {
      const threadId = await this.ensureThread();
      const body = { text: clean, identity_token: await this.identityToken() };
      const url = `${this.apiBase}/api/chat/threads/${threadId}/messages`;
      const reply = await firstValueFrom(this.http.post<{ messages: Message[] }>(url, body));
      this.merge(reply.messages);
      return true;
    } catch {
      this.dropPending();
      this.error.set(this.unavailable('No pudimos enviar tu mensaje.'));
      return false;
    } finally {
      this.sending.set(false);
    }
  }

  async requestHandoff(): Promise<void> {
    this.error.set(null);
    try {
      const threadId = await this.ensureThread();
      const url = `${this.apiBase}/api/chat/threads/${threadId}/handoff`;
      const result = await firstValueFrom(
        this.http.post<{ kind: 'LIVE' | 'CALLBACK'; message: string }>(url, {}),
      );
      this.handoffRequested.set(true);
      this.entries.update((list) => [
        ...list,
        { seq: null, author: 'SYSTEM', text: result.message },
      ]);
      void this.refresh();
    } catch {
      this.error.set(this.unavailable('No pudimos contactar a una persona.'));
    }
  }

  /** Fetches the messages after the last one we have. Polling errors are retried on the next tick. */
  async refresh(): Promise<void> {
    if (!this.threadId || this.polling) {
      return;
    }
    this.polling = true;
    const threadId = this.threadId;
    try {
      const url = `${this.apiBase}/api/chat/threads/${threadId}/messages`;
      const params = { after_seq: this.lastSeq() };
      const page = await firstValueFrom(
        this.http.get<{ mode: Mode; messages: Message[] }>(url, { params }),
      );
      if (threadId === this.threadId) {
        this.historyLoaded = true;
        this.mode.set(page.mode);
        this.merge(page.messages);
      }
    } catch (error) {
      if (
        error instanceof HttpErrorResponse &&
        error.status === 404 &&
        threadId === this.threadId
      ) {
        this.forgetThread();
      }
    } finally {
      this.polling = false;
    }
  }

  /** The company site logged the visitor out (Cleo.reset()): forget everything local. */
  reset(): void {
    this.token = null;
    this.error.set(null);
    this.forgetThread();
  }

  private async ensureThread(): Promise<string> {
    if (this.threadId && this.mode() !== 'CLOSED') {
      return this.threadId;
    }
    // A new thread starts empty, except for the message being sent.
    const pending = this.entries().filter((entry) => entry.pending);
    this.forgetThread();
    this.entries.set(pending);
    const url = `${this.apiBase}/api/chat/${encodeURIComponent(this.tenant)}/threads`;
    const body = { identity_token: await this.identityToken() };
    const { thread_id } = await firstValueFrom(this.http.post<{ thread_id: string }>(url, body));
    this.threadId = thread_id;
    this.historyLoaded = true;
    writeStorage(this.storageKey, thread_id);
    return thread_id;
  }

  private forgetThread(): void {
    this.threadId = null;
    this.historyLoaded = false;
    this.entries.set([]);
    this.mode.set('BOT');
    this.handoffRequested.set(false);
    writeStorage(this.storageKey, null);
  }

  /** A valid token from the company site, or undefined (PUBLIC level). A null is not cached. */
  private async identityToken(): Promise<string | undefined> {
    const getToken = window.cleoGetToken;
    if (typeof getToken !== 'function') {
      return undefined;
    }
    if (this.token && secondsLeft(this.token) > TOKEN_RENEW_SECONDS) {
      return this.token;
    }
    try {
      this.token = (await getToken()) || null;
    } catch {
      this.token = null;
    }
    return this.token ?? undefined;
  }

  /**
   * The end of the gap-free run of known messages (seq starts at 1 with no gaps). A POST only
   * returns the messages it created, so an advisor message written just before it would be
   * skipped if polling continued after the highest seq seen.
   */
  private lastSeq(): number {
    const known = new Set(this.entries().map((entry) => entry.seq));
    let last = 0;
    while (known.has(last + 1)) last++;
    return last;
  }

  private dropPending(): void {
    this.entries.update((list) => list.filter((entry) => !entry.pending));
  }

  /**
   * Adds new messages in `seq` order, once. A server SYSTEM message replaces an equal local one,
   * and the saved customer message replaces the pending one (in the same update: no flicker).
   */
  private merge(messages: Message[]): void {
    const savedCustomer = messages.some((m) => m.author === 'CUSTOMER');
    this.entries.update((all) => {
      const current = savedCustomer ? all.filter((entry) => !entry.pending) : all;
      const known = new Set(current.map((entry) => entry.seq));
      const fresh = messages.filter((m) => !known.has(m.seq)).sort((a, b) => a.seq - b.seq);
      const serverNotices = new Set(fresh.filter((m) => m.author === 'SYSTEM').map((m) => m.text));
      const kept = current.filter((entry) => entry.seq !== null || !serverNotices.has(entry.text));
      return inSeqOrder([
        ...kept,
        ...fresh.map(({ seq, author, text, advisor_name }) => ({
          seq,
          author,
          text,
          advisor_name,
        })),
      ]);
    });
  }

  private unavailable(what: string): string {
    const company = this.companyName() || 'la empresa';
    const { phone, whatsapp, email } = this.appearance() ?? {};
    const channels = [
      phone && `teléfono ${phone}`,
      whatsapp && `WhatsApp ${whatsapp}`,
      email && `correo ${email}`,
    ].filter(Boolean);
    const where = channels.length
      ? `escribe a ${company} por ${channels.join(', ')}`
      : `usa los otros canales de atención de ${company}`;
    return `${what} Inténtalo de nuevo en unos minutos o ${where}.`;
  }

  private stopPolling(): void {
    if (this.timer !== null) {
      clearInterval(this.timer);
      this.timer = null;
    }
  }
}

/** Server messages in seq order; a local notice (no seq) stays right after the message before it. */
function inSeqOrder(entries: ChatEntry[]): ChatEntry[] {
  let previous = 0;
  return entries
    .map((entry, index) => {
      if (entry.seq !== null) previous = entry.seq;
      return { entry, key: entry.seq ?? previous + 0.5, index };
    })
    .sort((a, b) => a.key - b.key || a.index - b.index)
    .map(({ entry }) => entry);
}
