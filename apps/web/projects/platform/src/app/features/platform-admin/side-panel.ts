import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  OnDestroy,
  afterNextRender,
  inject,
  input,
  output,
} from '@angular/core';
import { Icon } from '../../shared/ui/icon';

let nextId = 0;

/** Panel that slides in from the right (full screen on phones) for a create or edit form. */
@Component({
  selector: 'cleo-side-panel',
  imports: [Icon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '(document:keydown.escape)': 'closed.emit()' },
  template: `
    <div class="fixed inset-0 z-30 flex justify-end">
      <div class="absolute inset-0 bg-text/40" aria-hidden="true" (click)="closed.emit()"></div>
      <section
        class="relative flex h-full w-full flex-col bg-bg shadow-[0_8px_24px_rgb(11_18_32/0.08)] md:max-w-md md:border-l md:border-border"
        role="dialog"
        aria-modal="true"
        [attr.aria-labelledby]="titleId"
      >
        <header class="flex h-16 shrink-0 items-center justify-between border-b border-border px-4">
          <h2 class="text-lg font-semibold" [id]="titleId">{{ title() }}</h2>
          <button
            class="flex h-11 w-11 items-center justify-center rounded-[10px] text-text-muted hover:bg-surface"
            type="button"
            aria-label="Cerrar"
            (click)="closed.emit()"
          >
            <cleo-icon name="close" />
          </button>
        </header>
        <div class="flex-1 overflow-y-auto p-4 md:p-6">
          <ng-content />
        </div>
      </section>
    </div>
  `,
})
export class SidePanel implements OnDestroy {
  readonly title = input.required<string>();
  readonly closed = output<void>();

  protected readonly titleId = `side-panel-${++nextId}`;
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly opener = document.activeElement as HTMLElement | null;

  constructor() {
    afterNextRender(() => {
      const field = this.host.nativeElement.querySelector<HTMLElement>(
        'input:not([disabled]), select, textarea',
      );
      field?.focus();
    });
  }

  ngOnDestroy(): void {
    // Back to the button that opened the panel, so keyboard users do not lose their place.
    this.opener?.focus?.();
  }
}
