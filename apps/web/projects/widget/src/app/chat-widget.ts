import {
  afterNextRender,
  afterRenderEffect,
  ChangeDetectionStrategy,
  Component,
  computed,
  DestroyRef,
  ElementRef,
  inject,
  Injector,
  input,
  OnInit,
  signal,
  viewChild,
  ViewEncapsulation,
} from '@angular/core';
import { ChatService } from './chat.service';

const FOCUSABLE = 'button:not([disabled]), textarea:not([disabled]), a[href]';

/** Cléo's message split at blank lines: each paragraph is its own bubble. */
export function paragraphs(text: string): string[] {
  return text
    .split(/\n\s*\n/)
    .map((part) => part.trim())
    .filter((part) => part.length > 0);
}

/** <cleo-chat tenant="…" api-base="…">: the debtor's chat, defined as a custom element in main.ts. */
@Component({
  selector: 'cleo-chat',
  templateUrl: './chat-widget.html',
  styleUrl: './chat-widget.css',
  encapsulation: ViewEncapsulation.ShadowDom,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [ChatService],
})
export class ChatWidget implements OnInit {
  readonly tenant = input('');
  readonly apiBase = input('');

  protected readonly chat = inject(ChatService);
  private readonly injector = inject(Injector);

  protected readonly draft = signal('');
  protected readonly dark = signal(false);
  protected readonly assistantName = computed(
    () => this.chat.appearance()?.assistant_name ?? 'Cléo',
  );
  protected readonly companyName = computed(() => this.chat.companyName() || 'la empresa');
  protected readonly color = computed(() => this.chat.chatColor());
  protected readonly hoverColor = computed(() => {
    const color = this.color();
    return color ? `color-mix(in srgb, ${color} 85%, black)` : null;
  });
  protected readonly paragraphs = paragraphs;
  protected readonly canSend = computed(
    () => this.draft().trim().length > 0 && !this.chat.sending() && !this.chat.appearanceFailed(),
  );

  private readonly launcher = viewChild<ElementRef<HTMLButtonElement>>('launcher');
  private readonly textInput = viewChild<ElementRef<HTMLTextAreaElement>>('textInput');
  private readonly log = viewChild<ElementRef<HTMLElement>>('log');

  constructor() {
    if (typeof matchMedia === 'function') {
      const query = matchMedia('(prefers-color-scheme: dark)');
      const sync = () => this.dark.set(query.matches);
      sync();
      query.addEventListener('change', sync);
      inject(DestroyRef).onDestroy(() => query.removeEventListener('change', sync));
    }
    // Keep the latest message in view.
    afterRenderEffect(() => {
      this.chat.entries();
      this.chat.sending();
      const log = this.log()?.nativeElement;
      if (log) {
        log.scrollTop = log.scrollHeight;
      }
    });
  }

  ngOnInit(): void {
    this.chat.init(this.tenant(), this.apiBase() || location.origin);
  }

  protected open(): void {
    this.chat.open();
    afterNextRender(() => this.textInput()?.nativeElement.focus(), { injector: this.injector });
  }

  protected close(): void {
    this.chat.close();
    afterNextRender(() => this.launcher()?.nativeElement.focus(), { injector: this.injector });
  }

  protected async send(event?: Event): Promise<void> {
    event?.preventDefault();
    if (!this.canSend()) {
      return;
    }
    const text = this.draft();
    this.draft.set('');
    if (!(await this.chat.send(text))) {
      this.draft.set(text);
    }
    this.textInput()?.nativeElement.focus();
  }

  protected onEnter(event: Event): void {
    if (!(event as KeyboardEvent).shiftKey) {
      event.preventDefault();
      void this.send();
    }
  }

  /** Esc closes; Tab stays inside the panel (docs/arquitectura/widget.md §3, accessibility). */
  protected onPanelKeydown(event: KeyboardEvent): void {
    if (event.key === 'Escape') {
      this.close();
      return;
    }
    if (event.key !== 'Tab') {
      return;
    }
    const panel = event.currentTarget as HTMLElement;
    const focusable = Array.from(panel.querySelectorAll<HTMLElement>(FOCUSABLE));
    if (focusable.length === 0) {
      return;
    }
    const active = (panel.getRootNode() as Document | ShadowRoot).activeElement;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && active === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && active === last) {
      event.preventDefault();
      first.focus();
    }
  }
}
