import { CaseDetail, HandoffItem, InboxPage } from './inbox.service';

/** Builders for the advisor inbox specs. */
export function handoff(overrides: Partial<HandoffItem> = {}): HandoffItem {
  return {
    id: 'h-1',
    thread_id: 't-1',
    kind: 'LIVE',
    status: 'WAITING',
    reason: 'El cliente pidió hablar con una persona.',
    customer_label: 'Visitante sin sesión',
    has_session: false,
    preview: '¿Cómo pago mi deuda?',
    created_at: new Date(Date.now() - 4 * 60000).toISOString(),
    taken_at: null,
    ended_at: null,
    outcome: null,
    advisor_id: null,
    advisor_name: null,
    ...overrides,
  };
}

export function inboxPage(items: HandoffItem[] = [handoff()]): InboxPage {
  return {
    counts: { waiting: items.length, callbacks: 0, mine: 1, closed_today: 3 },
    is_available: true,
    items,
  };
}

export function caseDetail(overrides: Partial<HandoffItem> = {}): CaseDetail {
  return {
    handoff: handoff(overrides),
    summary: '',
    mode: 'ADVISOR',
    messages: [
      { seq: 1, author: 'CUSTOMER', text: 'hola', created_at: '', advisor_name: null },
      { seq: 2, author: 'BOT', text: 'Hola, soy Cléo', created_at: '', advisor_name: null },
      {
        seq: 3,
        author: 'SYSTEM',
        text: 'Un asesor continuará este chat en unos minutos.',
        created_at: '',
        advisor_name: null,
      },
      { seq: 4, author: 'ADVISOR', text: 'Te ayudo', created_at: '', advisor_name: 'Ana' },
    ],
  };
}
