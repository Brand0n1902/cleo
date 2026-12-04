import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  computed,
  effect,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { Icon } from '../../shared/ui/icon';
import { CaseDetail, ChatMessage, OUTCOME_LABELS, Outcome } from './inbox.service';

/**
 * One case: reason, summary, transcript and the actions of the advisor attending it.
 * Bubbles follow docs/diseno.md §5.1: the advisor's bubble is always distinct and labelled.
 */
@Component({
  selector: 'cleo-conversation',
  imports: [Icon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (detail(); as current) {
      <header class="flex shrink-0 items-center gap-2 border-b border-border px-2 py-2 lg:px-4">
        <button
          class="flex h-11 w-11 items-center justify-center rounded-[10px] text-text-muted hover:bg-surface lg:hidden"
          type="button"
          aria-label="Volver a la bandeja"
          (click)="back.emit()"
        >
          <cleo-icon name="chevronLeft" />
        </button>
        <div class="min-w-0 flex-1">
          <h2 class="truncate font-semibold">{{ current.handoff.customer_label }}</h2>
          <p class="truncate text-sm text-text-muted">{{ statusText() }}</p>
        </div>
        <button
          class="h-11 shrink-0 rounded-[10px] border border-border-strong px-3 text-sm font-medium hover:bg-surface xl:hidden"
          type="button"
          (click)="showCustomer.emit()"
        >
          Ficha
        </button>
      </header>

      <section class="shrink-0 border-b border-border bg-surface px-4 py-3 text-sm">
        <p><span class="font-semibold">Motivo:</span> {{ current.handoff.reason }}</p>
        @if (current.summary) {
          <p class="mt-1"><span class="font-semibold">Resumen:</span> {{ current.summary }}</p>
        }
        @if (current.handoff.preview) {
          <p class="mt-1 text-text-muted">
            <span class="font-semibold text-text">Consulta:</span> «{{ current.handoff.preview }}»
          </p>
        }
      </section>

      <ol #transcript class="min-h-0 flex-1 space-y-3 overflow-y-auto px-4 py-4" aria-live="polite">
        @for (message of current.messages; track message.seq) {
          <li [class]="rowClass(message)">
            @switch (message.author) {
              @case ('SYSTEM') {
                <p class="text-center text-sm text-text-muted">{{ message.text }}</p>
              }
              @case ('ADVISOR') {
                <div class="max-w-[85%] rounded-2xl bg-accent-soft px-4 py-2 text-on-accent-soft">
                  <p class="text-xs font-semibold" data-testid="advisor-label">
                    Asesor · {{ message.advisor_name }}
                  </p>
                  <p class="whitespace-pre-line">{{ message.text }}</p>
                </div>
              }
              @case ('BOT') {
                <div class="max-w-[85%] rounded-2xl bg-surface px-4 py-2 text-text">
                  <p class="text-xs font-semibold text-text-muted">Asistente virtual</p>
                  <p class="whitespace-pre-line">{{ message.text }}</p>
                </div>
              }
              @default {
                <div class="text-on-primary max-w-[85%] rounded-2xl bg-primary px-4 py-2">
                  <p class="whitespace-pre-line">{{ message.text }}</p>
                </div>
              }
            }
          </li>
        } @empty {
          <li class="text-center text-sm text-text-muted">Aún no hay mensajes.</li>
        }
      </ol>

      <footer class="shrink-0 border-t border-border p-3">
        @if (actionError()) {
          <p class="mb-2 text-sm text-danger" role="alert">{{ actionError() }}</p>
        }
        @if (current.handoff.status === 'WAITING') {
          <button
            class="text-on-primary h-11 w-full rounded-[10px] bg-primary px-4 font-medium hover:bg-primary-hover disabled:opacity-60"
            type="button"
            [disabled]="busy()"
            (click)="take.emit()"
          >
            Tomar caso
          </button>
        } @else if (isMine()) {
          @if (closing()) {
            <fieldset class="space-y-2">
              <legend class="mb-1 text-sm font-semibold">¿Cómo terminó el caso?</legend>
              @for (option of outcomes; track option.id) {
                <label
                  class="flex min-h-11 items-center gap-3 rounded-[10px] px-2 hover:bg-surface"
                >
                  <input
                    type="radio"
                    name="outcome"
                    [value]="option.id"
                    [checked]="outcome() === option.id"
                    (change)="outcome.set(option.id)"
                  />
                  {{ option.label }}
                </label>
              }
              <div class="flex gap-2 pt-1">
                <button
                  class="text-on-primary h-11 flex-1 rounded-[10px] bg-primary px-4 font-medium hover:bg-primary-hover disabled:opacity-60"
                  type="button"
                  [disabled]="!outcome() || busy()"
                  (click)="confirmClose()"
                >
                  Cerrar caso
                </button>
                <button
                  class="h-11 rounded-[10px] border border-border-strong px-4 font-medium hover:bg-surface"
                  type="button"
                  (click)="closing.set(false)"
                >
                  Cancelar
                </button>
              </div>
            </fieldset>
          } @else {
            <label class="sr-only" for="reply">Respuesta al cliente</label>
            <div class="flex items-end gap-2">
              <textarea
                id="reply"
                class="max-h-40 min-h-11 flex-1 resize-none rounded-[10px] border border-border-strong bg-bg px-3 py-2.5 text-text"
                rows="1"
                placeholder="Escribe tu respuesta"
                [value]="draft()"
                [disabled]="busy()"
                (input)="draft.set($any($event.target).value)"
                (keydown)="onKeydown($event)"
              ></textarea>
              <button
                class="text-on-primary h-11 shrink-0 rounded-[10px] bg-primary px-4 font-medium hover:bg-primary-hover disabled:opacity-60"
                type="button"
                [disabled]="!draft().trim() || busy()"
                (click)="submit()"
              >
                Enviar
              </button>
            </div>
            <p class="mt-1 hidden text-xs text-text-muted md:block">
              Enter envía · Shift + Enter agrega una línea
            </p>
            <div class="mt-2 flex gap-2">
              <button
                class="h-11 flex-1 rounded-[10px] border border-border-strong px-3 text-sm font-medium hover:bg-surface disabled:opacity-60"
                type="button"
                [disabled]="busy()"
                (click)="returnToBot.emit()"
              >
                Devolver a Cléo
              </button>
              <button
                class="h-11 flex-1 rounded-[10px] border border-border-strong px-3 text-sm font-medium hover:bg-surface disabled:opacity-60"
                type="button"
                [disabled]="busy()"
                (click)="closing.set(true)"
              >
                Cerrar
              </button>
            </div>
          }
        } @else {
          <p class="text-center text-sm text-text-muted">{{ statusText() }}</p>
        }
      </footer>
    } @else if (loading()) {
      <p class="m-auto p-6 text-sm text-text-muted">Cargando conversación…</p>
    } @else {
      <div class="m-auto flex flex-col items-center gap-2 p-6 text-center text-text-muted">
        <cleo-icon name="inbox" [size]="32" />
        <p class="text-sm">Elige un caso de la bandeja para ver la conversación.</p>
      </div>
    }
  `,
})
export class Conversation {
  readonly detail = input<CaseDetail | null>(null);
  readonly loading = input(false);
  readonly myId = input<string | null>(null);
  readonly busy = input(false);
  readonly actionError = input<string | null>(null);
  readonly take = output<void>();
  /** Emits the text; the page clears the draft by calling `clearDraft()` once it is sent. */
  readonly send = output<string>();
  readonly returnToBot = output<void>();
  readonly closeCase = output<Outcome>();
  readonly back = output<void>();
  readonly showCustomer = output<void>();

  protected readonly draft = signal('');
  protected readonly closing = signal(false);
  protected readonly outcome = signal<Outcome | null>(null);
  protected readonly outcomes = (Object.keys(OUTCOME_LABELS) as Outcome[]).map((id) => ({
    id,
    label: OUTCOME_LABELS[id],
  }));
  private readonly transcript = viewChild<ElementRef<HTMLElement>>('transcript');

  protected readonly isMine = computed(() => {
    const handoff = this.detail()?.handoff;
    return handoff?.status === 'TAKEN' && handoff.advisor_id === this.myId();
  });

  protected readonly statusText = computed(() => {
    const handoff = this.detail()?.handoff;
    if (!handoff) return '';
    switch (handoff.status) {
      case 'WAITING':
        return handoff.kind === 'LIVE' ? 'Esperando a un asesor' : 'Pidió que lo contacten';
      case 'TAKEN':
        return this.isMine()
          ? 'Lo atiendes tú'
          : `Lo atiende ${handoff.advisor_name ?? 'otro asesor'}`;
      case 'RETURNED':
        return 'Devuelto a Cléo';
      default:
        return `Cerrado · ${handoff.outcome ? OUTCOME_LABELS[handoff.outcome] : ''}`;
    }
  });

  private readonly caseId = computed(() => this.detail()?.handoff.id ?? null);
  private readonly messageCount = computed(() => this.detail()?.messages.length ?? 0);

  constructor() {
    // Keep the newest message in view when new messages arrive (not on every poll).
    effect(() => {
      const count = this.messageCount();
      const element = this.transcript()?.nativeElement;
      if (count && element) queueMicrotask(() => (element.scrollTop = element.scrollHeight));
    });
    // A different case starts with an empty draft and no closing panel.
    effect(() => {
      this.caseId();
      this.draft.set('');
      this.closing.set(false);
      this.outcome.set(null);
    });
  }

  clearDraft(): void {
    this.draft.set('');
  }

  protected onKeydown(event: KeyboardEvent): void {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      this.submit();
    }
  }

  protected submit(): void {
    const text = this.draft().trim();
    if (text && !this.busy()) this.send.emit(text);
  }

  protected confirmClose(): void {
    const outcome = this.outcome();
    if (outcome) this.closeCase.emit(outcome);
  }

  protected rowClass(message: ChatMessage): string {
    if (message.author === 'SYSTEM') return 'flex justify-center';
    return message.author === 'CUSTOMER' ? 'flex justify-end' : 'flex justify-start';
  }
}
