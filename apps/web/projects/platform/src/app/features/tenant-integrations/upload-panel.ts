import { ChangeDetectionStrategy, Component, inject, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { errorMessage } from '../../core/auth.service';
import { Icon } from '../../shared/ui/icon';
import { IntegrationsService, UploadErrors, uploadErrors } from './integrations.service';

type Mode = 'file' | 'paste';

/** Upload the company's APIs as Cléo's JSON, from a file or pasted. All or nothing. */
@Component({
  selector: 'cleo-upload-panel',
  imports: [FormsModule, Icon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './upload-panel.html',
})
export class UploadPanel {
  private readonly service = inject(IntegrationsService);

  readonly uploaded = output<string[]>();

  protected readonly mode = signal<Mode>('file');
  protected readonly text = signal('');
  protected readonly fileName = signal<string | null>(null);
  protected readonly busy = signal(false);
  protected readonly problem = signal<UploadErrors | null>(null);
  protected readonly saved = signal<string[] | null>(null);

  protected async readFile(event: Event): Promise<void> {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (!file) return;
    this.fileName.set(file.name);
    this.text.set(await file.text());
    this.problem.set(null);
    this.saved.set(null);
  }

  protected async submit(): Promise<void> {
    if (this.busy() || !this.text().trim()) return;
    this.problem.set(null);
    this.saved.set(null);
    let json: unknown;
    try {
      json = JSON.parse(this.text());
    } catch {
      this.problem.set({
        detail: 'El JSON no es válido. Revisa comas, comillas y llaves, y vuelve a intentarlo.',
        errors: [],
      });
      return;
    }
    this.busy.set(true);
    try {
      const { saved } = await this.service.upload(json);
      this.saved.set(saved);
      this.text.set('');
      this.fileName.set(null);
      this.uploaded.emit(saved);
    } catch (error) {
      this.problem.set(uploadErrors(error) ?? { detail: errorMessage(error), errors: [] });
    } finally {
      this.busy.set(false);
    }
  }
}
