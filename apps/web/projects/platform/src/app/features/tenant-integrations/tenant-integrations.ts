import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { errorMessage } from '../../core/auth.service';
import { TenantContext } from '../../core/tenant-context';
import { Icon } from '../../shared/ui/icon';
import { IntegrationsService, ToolIntegration } from './integrations.service';
import { UploadPanel } from './upload-panel';

/** «Integraciones»: the company APIs Cléo's tools call, one per tool. */
@Component({
  selector: 'cleo-tenant-integrations',
  imports: [Icon, UploadPanel],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './tenant-integrations.html',
})
export class TenantIntegrations {
  private readonly service = inject(IntegrationsService);
  private readonly tenant = inject(TenantContext);

  protected readonly tools = signal<ToolIntegration[] | null>(null);
  protected readonly loadError = signal<string | null>(null);
  protected readonly busyTool = signal<string | null>(null);
  protected readonly confirmingDelete = signal<string | null>(null);
  protected readonly status = signal<string | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly nothingConfigured = computed(
    () => this.tools()?.every((tool) => tool.api === null) ?? false,
  );

  constructor() {
    effect(() => {
      // Reload when the owner picks another company.
      if (this.tenant.tenantId()) untracked(() => void this.load());
    });
  }

  protected async load(): Promise<void> {
    this.loadError.set(null);
    try {
      this.tools.set(await this.service.list());
    } catch (error) {
      this.tools.set(null);
      this.loadError.set(errorMessage(error, 'No pudimos cargar las integraciones.'));
    }
  }

  protected async setEnabled(item: ToolIntegration, isEnabled: boolean): Promise<void> {
    await this.change(item.tool, async () => {
      const api = await this.service.setEnabled(item.tool, isEnabled);
      this.tools.update(
        (tools) => tools?.map((t) => (t.tool === item.tool ? { ...t, api } : t)) ?? null,
      );
      this.status.set(
        isEnabled ? `${item.label}: activada.` : `${item.label}: desactivada. Cléo no la usará.`,
      );
    });
  }

  protected async confirmDelete(item: ToolIntegration): Promise<void> {
    await this.change(item.tool, async () => {
      await this.service.remove(item.tool);
      this.tools.update(
        (tools) => tools?.map((t) => (t.tool === item.tool ? { ...t, api: null } : t)) ?? null,
      );
      this.confirmingDelete.set(null);
      this.status.set(`${item.label}: API borrada.`);
    });
  }

  protected async downloadTemplate(): Promise<void> {
    this.error.set(null);
    try {
      const json = await this.service.template();
      const blob = new Blob([JSON.stringify(json, null, 2) + '\n'], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'cleo-apis-plantilla.json';
      link.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      this.error.set(errorMessage(error, 'No pudimos descargar la plantilla.'));
    }
  }

  private async change(tool: string, action: () => Promise<void>): Promise<void> {
    if (this.busyTool()) return;
    this.busyTool.set(tool);
    this.status.set(null);
    this.error.set(null);
    try {
      await action();
    } catch (error) {
      this.error.set(errorMessage(error));
      await this.load();
    } finally {
      this.busyTool.set(null);
    }
  }
}
