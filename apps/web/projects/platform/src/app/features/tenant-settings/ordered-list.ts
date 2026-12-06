import { HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { errorMessage } from '../../core/auth.service';
import { TenantContext } from '../../core/tenant-context';
import { Icon } from '../../shared/ui/icon';
import { ListConfig, ListItem, TenantSettingsService } from './tenant-settings.service';

const NEW = 'new';

/** An ordered list of two-text items (FAQ, payment methods): edit inline, add, delete, reorder. */
@Component({
  selector: 'cleo-ordered-list',
  imports: [FormsModule, NgTemplateOutlet, Icon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './ordered-list.html',
})
export class OrderedList {
  private readonly service = inject(TenantSettingsService);
  private readonly tenant = inject(TenantContext);

  readonly config = input.required<ListConfig>();

  protected readonly items = signal<ListItem[] | null>(null);
  protected readonly loadError = signal<string | null>(null);
  /** Id of the item being edited, 'new' while adding, or null. */
  protected readonly editing = signal<string | null>(null);
  protected readonly draftTitle = signal('');
  protected readonly draftBody = signal('');
  protected readonly confirmingDelete = signal<string | null>(null);
  protected readonly busy = signal(false);
  protected readonly status = signal<string | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly NEW = NEW;

  constructor() {
    effect(() => {
      // Reload when the list changes or the owner picks another company.
      this.config();
      if (this.tenant.tenantId()) untracked(() => void this.load());
    });
  }

  protected async load(): Promise<void> {
    this.items.set(null);
    this.loadError.set(null);
    this.editing.set(null);
    try {
      this.items.set(await this.service.list(this.config()));
    } catch (error) {
      this.loadError.set(errorMessage(error, 'No pudimos cargar la lista.'));
    }
  }

  protected startNew(): void {
    this.edit(NEW, '', '');
  }

  protected startEdit(item: ListItem): void {
    this.edit(item.id, item.title, item.body);
  }

  protected cancel(): void {
    this.editing.set(null);
    this.error.set(null);
  }

  protected async save(): Promise<void> {
    const id = this.editing();
    const title = this.draftTitle().trim();
    const body = this.draftBody().trim();
    if (!id || !title || !body) return;
    await this.run(async () => {
      if (id === NEW) {
        const created = await this.service.create(this.config(), title, body);
        this.items.update((items) => [...(items ?? []), created]);
        this.status.set(this.config().labels.added);
      } else {
        const updated = await this.service.update(this.config(), id, title, body);
        this.items.update((items) => items?.map((i) => (i.id === id ? updated : i)) ?? null);
        this.status.set('Cambios guardados.');
      }
      this.editing.set(null);
    });
  }

  protected askDelete(id: string): void {
    this.confirmingDelete.set(id);
  }

  protected async confirmDelete(id: string): Promise<void> {
    await this.run(async () => {
      await this.service.remove(this.config(), id);
      this.items.update((items) => items?.filter((i) => i.id !== id) ?? null);
      this.confirmingDelete.set(null);
      this.status.set(this.config().labels.deleted);
    });
  }

  protected async move(index: number, delta: -1 | 1): Promise<void> {
    const items = this.items();
    const target = index + delta;
    if (!items || target < 0 || target >= items.length) return;
    const reordered = [...items];
    [reordered[index], reordered[target]] = [reordered[target], reordered[index]];
    this.items.set(reordered); // Optimistic: the API confirms or we restore.
    const ok = await this.run(async () => {
      this.items.set(
        await this.service.reorder(
          this.config(),
          reordered.map((i) => i.id),
        ),
      );
      this.status.set('Orden guardado.');
    });
    if (!ok) this.items.set(items);
  }

  private edit(id: string, title: string, body: string): void {
    this.editing.set(id);
    this.draftTitle.set(title);
    this.draftBody.set(body);
    this.confirmingDelete.set(null);
    this.error.set(null);
    this.status.set(null);
  }

  /** Runs a change with busy/status/error handling. A 404 or 409 means the list is stale. */
  private async run(action: () => Promise<void>): Promise<boolean> {
    if (this.busy()) return false;
    this.busy.set(true);
    this.error.set(null);
    this.status.set(null);
    try {
      await action();
      return true;
    } catch (error) {
      this.error.set(errorMessage(error));
      if (error instanceof HttpErrorResponse && (error.status === 404 || error.status === 409)) {
        const message = this.error();
        await this.load();
        this.error.set(message);
      }
      return false;
    } finally {
      this.busy.set(false);
    }
  }
}
