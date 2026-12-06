import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { TenantContext } from '../../core/tenant-context';

export type InboxTab = 'waiting' | 'callbacks' | 'mine' | 'closed_today';
export type Author = 'CUSTOMER' | 'BOT' | 'ADVISOR' | 'SYSTEM';
export type Outcome = 'RESOLVED' | 'AGREEMENT_REGISTERED' | 'NO_RESPONSE' | 'OTHER_CHANNEL';
export type HandoffStatus = 'WAITING' | 'TAKEN' | 'RETURNED' | 'CLOSED';

export interface HandoffItem {
  id: string;
  thread_id: string;
  kind: 'LIVE' | 'CALLBACK';
  status: HandoffStatus;
  reason: string;
  customer_label: string;
  has_session: boolean;
  /** The customer's latest message. */
  preview: string;
  created_at: string;
  taken_at: string | null;
  ended_at: string | null;
  outcome: Outcome | null;
  advisor_id: string | null;
  advisor_name: string | null;
}

export interface InboxPage {
  counts: Record<InboxTab, number>;
  is_available: boolean;
  items: HandoffItem[];
}

export interface ChatMessage {
  seq: number;
  author: Author;
  text: string;
  created_at: string;
  advisor_name: string | null;
}

export interface CaseDetail {
  handoff: HandoffItem;
  /** Empty until the AI writes it. */
  summary: string;
  mode: 'BOT' | 'ADVISOR' | 'CLOSED';
  messages: ChatMessage[];
}

/** Amounts arrive as decimal strings and are shown as they are: the screen never calculates. */
export interface Campaign {
  id: string;
  description: string;
  discount_percent: string;
  currency: string;
  discounted_amount: string;
  max_installments: number;
  valid_until: string;
}

export interface Debt {
  id: string;
  origin_entity: string;
  currency: string;
  status: 'OVERDUE' | 'IN_AGREEMENT' | 'PAID' | 'JUDICIAL';
  pending_amount: string;
  total_amount: string;
  negotiation: 'ONLINE' | 'ADVISOR' | 'NONE';
  campaigns: Campaign[];
}

export interface CnaStatus {
  kind: 'ORIGINAL' | 'DUPLICATE' | null;
  stages: { name: string; reached_at: string | null }[];
  delivery_channel: string | null;
}

export interface CustomerCard {
  has_session: boolean;
  customer_label: string;
  available: boolean;
  notice: string | null;
  debts: Debt[];
  cna: CnaStatus | null;
}

const BASE = '/api/platform/inbox';

/** «Bandeja» endpoints, always on the company chosen in TenantContext. */
@Injectable({ providedIn: 'root' })
export class InboxService {
  private readonly http = inject(HttpClient);
  private readonly tenant = inject(TenantContext);

  private options(params: HttpParams = new HttpParams()) {
    return { params: this.tenant.withTenant(params) };
  }

  list(tab: InboxTab): Promise<InboxPage> {
    return firstValueFrom(
      this.http.get<InboxPage>(`${BASE}/handoffs`, this.options(new HttpParams().set('tab', tab))),
    );
  }

  detail(id: string, afterSeq = 0): Promise<CaseDetail> {
    return firstValueFrom(
      this.http.get<CaseDetail>(
        `${BASE}/handoffs/${id}`,
        this.options(new HttpParams().set('after_seq', afterSeq)),
      ),
    );
  }

  customer(id: string): Promise<CustomerCard> {
    return firstValueFrom(
      this.http.get<CustomerCard>(`${BASE}/handoffs/${id}/customer`, this.options()),
    );
  }

  take(id: string): Promise<HandoffItem> {
    return firstValueFrom(
      this.http.post<HandoffItem>(`${BASE}/handoffs/${id}/take`, null, this.options()),
    );
  }

  reply(id: string, text: string): Promise<{ messages: ChatMessage[] }> {
    return firstValueFrom(
      this.http.post<{ messages: ChatMessage[] }>(
        `${BASE}/handoffs/${id}/messages`,
        { text },
        this.options(),
      ),
    );
  }

  returnToBot(id: string): Promise<HandoffItem> {
    return firstValueFrom(
      this.http.post<HandoffItem>(`${BASE}/handoffs/${id}/return`, null, this.options()),
    );
  }

  close(id: string, outcome: Outcome): Promise<HandoffItem> {
    return firstValueFrom(
      this.http.post<HandoffItem>(`${BASE}/handoffs/${id}/close`, { outcome }, this.options()),
    );
  }

  setAvailability(isAvailable: boolean): Promise<{ is_available: boolean }> {
    return firstValueFrom(
      this.http.put<{ is_available: boolean }>(
        `${BASE}/availability`,
        { is_available: isAvailable },
        this.options(),
      ),
    );
  }
}

export const OUTCOME_LABELS: Record<Outcome, string> = {
  RESOLVED: 'Resuelto',
  AGREEMENT_REGISTERED: 'Acuerdo registrado',
  NO_RESPONSE: 'Sin respuesta del cliente',
  OTHER_CHANNEL: 'Pasó a otro canal',
};

/** "hace un momento", "hace 4 min", "hace 2 h 5 min". */
export function elapsed(since: string, now: number): string {
  const minutes = Math.max(0, Math.floor((now - new Date(since).getTime()) / 60000));
  if (minutes < 1) return 'hace un momento';
  if (minutes < 60) return `hace ${minutes} min`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest ? `hace ${hours} h ${rest} min` : `hace ${hours} h`;
}
