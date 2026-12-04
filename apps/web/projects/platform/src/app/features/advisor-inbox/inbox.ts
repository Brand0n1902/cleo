import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { AuthService, errorMessage } from '../../core/auth.service';
import { CaseList } from './case-list';
import { Conversation } from './conversation';
import { CustomerPanel } from './customer-panel';
import {
  CaseDetail,
  CustomerCard,
  InboxPage,
  InboxService,
  InboxTab,
  Outcome,
} from './inbox.service';

export const POLL_MS = 5000;

/** On the phone one panel at a time; lg shows list + one panel; xl shows all three. */
type View = 'list' | 'conversation' | 'customer';

/**
 * «Bandeja»: the cases Cléo handed to a person. Polls every 5 s (list and the open case, only
 * the messages after the last seq); WebSocket comes in the final project.
 */
@Component({
  selector: 'cleo-advisor-inbox',
  imports: [CaseList, Conversation, CustomerPanel],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="mb-4 flex items-center justify-between gap-3">
      <h1 class="text-2xl font-semibold">Bandeja</h1>
      <button
        class="flex h-11 items-center gap-2 rounded-[10px] border border-border-strong px-3 text-sm font-medium hover:bg-surface disabled:opacity-60"
        type="button"
        role="switch"
        [attr.aria-checked]="available()"
        [disabled]="page() === null || savingAvailability()"
        (click)="toggleAvailability()"
      >
        <span
          class="h-2.5 w-2.5 rounded-full"
          [class]="available() ? 'bg-success' : 'bg-border-strong'"
          aria-hidden="true"
        ></span>
        {{ available() ? 'Disponible' : 'No disponible' }}
      </button>
    </div>

    <div
      class="flex h-[calc(100dvh-14rem)] min-h-[420px] overflow-hidden rounded-xl border border-border md:h-[calc(100dvh-11.5rem)] lg:grid lg:grid-cols-[320px_minmax(0,1fr)] xl:grid-cols-[320px_minmax(0,1fr)_360px]"
    >
      <cleo-case-list
        [class]="listClass()"
        [page]="page()"
        [tab]="tab()"
        [selectedId]="selectedId()"
        [error]="listError()"
        [now]="now()"
        (tabChange)="changeTab($event)"
        (selected)="select($event)"
      />
      <cleo-conversation
        [class]="conversationClass()"
        [detail]="detail()"
        [loading]="detailLoading()"
        [myId]="myId()"
        [busy]="busy()"
        [actionError]="actionError()"
        (take)="take()"
        (send)="send($event)"
        (returnToBot)="returnToBot()"
        (closeCase)="close($event)"
        (back)="view.set('list')"
        (showCustomer)="view.set('customer')"
      />
      <cleo-customer-panel
        [class]="customerClass()"
        [card]="card()"
        [loading]="cardLoading()"
        [error]="cardError()"
        (back)="view.set('conversation')"
        (reload)="loadCard()"
      />
    </div>
  `,
})
export class AdvisorInbox {
  private readonly inbox = inject(InboxService);
  private readonly auth = inject(AuthService);
  private readonly conversation = viewChild.required(Conversation);

  protected readonly tab = signal<InboxTab>('waiting');
  protected readonly page = signal<InboxPage | null>(null);
  protected readonly listError = signal<string | null>(null);
  protected readonly now = signal(Date.now());
  protected readonly view = signal<View>('list');

  protected readonly selectedId = signal<string | null>(null);
  protected readonly detail = signal<CaseDetail | null>(null);
  protected readonly detailLoading = signal(false);
  protected readonly busy = signal(false);
  protected readonly actionError = signal<string | null>(null);

  protected readonly card = signal<CustomerCard | null>(null);
  protected readonly cardLoading = signal(false);
  protected readonly cardError = signal<string | null>(null);

  protected readonly savingAvailability = signal(false);
  protected readonly available = computed(() => this.page()?.is_available ?? false);
  protected readonly myId = computed(() => this.auth.me()?.id ?? null);

  protected readonly listClass = computed(() =>
    panel(this.view() === 'list', 'lg:flex lg:border-r lg:border-border'),
  );
  protected readonly conversationClass = computed(() =>
    panel(this.view() === 'conversation', this.view() === 'customer' ? 'xl:flex' : 'lg:flex'),
  );
  protected readonly customerClass = computed(() =>
    panel(this.view() === 'customer', 'xl:flex xl:border-l xl:border-border'),
  );

  constructor() {
    void this.loadList();
    const timer = setInterval(() => void this.poll(), POLL_MS);
    inject(DestroyRef).onDestroy(() => clearInterval(timer));
  }

  protected changeTab(tab: InboxTab): void {
    this.tab.set(tab);
    this.page.update((page) => (page ? { ...page, items: [] } : page));
    void this.loadList();
  }

  protected async select(id: string): Promise<void> {
    this.selectedId.set(id);
    this.view.set('conversation');
    this.detail.set(null);
    this.actionError.set(null);
    this.detailLoading.set(true);
    try {
      this.detail.set(await this.inbox.detail(id));
    } catch (error) {
      this.actionError.set(errorMessage(error, 'No pudimos abrir la conversación.'));
    } finally {
      this.detailLoading.set(false);
    }
    void this.loadCard();
  }

  async loadCard(): Promise<void> {
    const id = this.selectedId();
    if (!id) return;
    this.cardLoading.set(true);
    this.cardError.set(null);
    try {
      const card = await this.inbox.customer(id);
      if (this.selectedId() === id) this.card.set(card);
    } catch (error) {
      this.cardError.set(errorMessage(error, 'No pudimos cargar la ficha del cliente.'));
    } finally {
      this.cardLoading.set(false);
    }
  }

  protected async take(): Promise<void> {
    await this.act((id) => this.inbox.take(id));
  }

  protected async returnToBot(): Promise<void> {
    await this.act((id) => this.inbox.returnToBot(id));
  }

  protected async close(outcome: Outcome): Promise<void> {
    await this.act((id) => this.inbox.close(id, outcome));
  }

  protected async send(text: string): Promise<void> {
    const sent = await this.act((id) => this.inbox.reply(id, text));
    if (sent) this.conversation().clearDraft();
  }

  protected async toggleAvailability(): Promise<void> {
    this.savingAvailability.set(true);
    try {
      const result = await this.inbox.setAvailability(!this.available());
      this.page.update((page) => (page ? { ...page, is_available: result.is_available } : page));
    } catch (error) {
      this.listError.set(errorMessage(error, 'No pudimos cambiar tu disponibilidad.'));
    } finally {
      this.savingAvailability.set(false);
    }
  }

  /** Runs an action on the open case, then refreshes the case and the list. */
  private async act(action: (id: string) => Promise<unknown>): Promise<boolean> {
    const id = this.selectedId();
    if (!id || this.busy()) return false;
    this.busy.set(true);
    this.actionError.set(null);
    try {
      await action(id);
      await Promise.all([this.refreshDetail(), this.loadList()]);
      return true;
    } catch (error) {
      this.actionError.set(errorMessage(error));
      await Promise.all([this.refreshDetail(), this.loadList()]);
      return false;
    } finally {
      this.busy.set(false);
    }
  }

  private async poll(): Promise<void> {
    this.now.set(Date.now());
    await Promise.all([this.loadList(), this.refreshDetail()]);
  }

  private async loadList(): Promise<void> {
    const tab = this.tab();
    try {
      const page = await this.inbox.list(tab);
      if (this.tab() === tab) this.page.set(page);
      this.listError.set(null);
    } catch (error) {
      this.listError.set(errorMessage(error, 'No pudimos cargar la bandeja. Reintentando…'));
    }
  }

  /** Only the messages after the last seq; the case header is replaced. */
  private async refreshDetail(): Promise<void> {
    const current = this.detail();
    const id = this.selectedId();
    if (!current || !id || current.handoff.id !== id) return;
    const lastSeq = current.messages.at(-1)?.seq ?? 0;
    try {
      const fresh = await this.inbox.detail(id, lastSeq);
      if (this.selectedId() !== id) return;
      this.detail.update((previous) => ({
        ...fresh,
        messages: [
          ...(previous?.messages ?? []),
          ...fresh.messages.filter((message) => message.seq > lastSeq),
        ],
      }));
    } catch {
      // The next poll tries again; the open conversation stays on screen.
    }
  }
}

function panel(visible: boolean, wide: string): string {
  return `min-h-0 min-w-0 flex-1 flex-col ${visible ? 'flex' : 'hidden'} ${wide}`;
}
