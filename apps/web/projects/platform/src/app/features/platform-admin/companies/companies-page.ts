import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { errorMessage } from '../../../core/auth.service';
import { TenantContext } from '../../../core/tenant-context';
import { Icon } from '../../../shared/ui/icon';
import { AdminApi, Company, NewCompanyForm, matches } from '../admin-api';
import { SidePanel } from '../side-panel';

/** 'Recuperos Andinos S.A.C.' → 'recuperos-andinos-s-a-c' (same rule as the API). */
export function slugify(name: string): string {
  return name
    .normalize('NFKD')
    .replace(/[^\x00-\x7f]/g, '') // eslint-disable-line no-control-regex
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 64)
    .replace(/-+$/g, '');
}

const DEFAULTS: NewCompanyForm = {
  name: '',
  slug: '',
  description: '',
  assistant_name: 'Cléo',
  timezone: 'America/Lima',
};

type Panel = { mode: 'create' } | { mode: 'edit'; company: Company };

function timezones(): string[] {
  try {
    return Intl.supportedValuesOf('timeZone');
  } catch {
    return ['America/Lima', 'America/Bogota', 'America/Mexico_City', 'America/Santiago'];
  }
}

@Component({
  selector: 'cleo-companies-page',
  imports: [FormsModule, NgTemplateOutlet, Icon, SidePanel],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './companies-page.html',
})
export class CompaniesPage {
  private readonly api = inject(AdminApi);
  private readonly router = inject(Router);
  private readonly tenant = inject(TenantContext);

  protected readonly companies = signal<Company[] | null>(null);
  protected readonly loadError = signal<string | null>(null);
  protected readonly query = signal('');
  protected readonly created = signal<Company | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly confirming = signal<string | null>(null);
  protected readonly actionError = signal<string | null>(null);

  protected readonly panel = signal<Panel | null>(null);
  protected readonly form = signal<NewCompanyForm>({ ...DEFAULTS });
  /** Until the owner edits the address by hand, it follows the name. */
  protected readonly slugTouched = signal(false);
  protected readonly saving = signal(false);
  protected readonly panelError = signal<string | null>(null);

  protected readonly timezones = timezones();
  protected readonly filtered = computed(() =>
    (this.companies() ?? []).filter((c) => matches(this.query(), c.name, c.slug)),
  );
  protected readonly formValid = computed(() => {
    const f = this.form();
    return !!f.name.trim() && /^[a-z0-9]+(-[a-z0-9]+)*$/.test(f.slug);
  });

  constructor() {
    void this.load();
  }

  protected async load(): Promise<void> {
    this.loadError.set(null);
    try {
      this.companies.set(await this.api.listCompanies());
    } catch (error) {
      this.loadError.set(errorMessage(error, 'No pudimos cargar las empresas.'));
    }
  }

  protected openCreate(): void {
    this.form.set({ ...DEFAULTS });
    this.slugTouched.set(false);
    this.openPanel({ mode: 'create' });
  }

  protected openEdit(company: Company): void {
    this.form.set({ ...DEFAULTS, ...company });
    this.slugTouched.set(true);
    this.openPanel({ mode: 'edit', company });
  }

  private openPanel(panel: Panel): void {
    this.panelError.set(null);
    this.notice.set(null);
    this.created.set(null);
    this.confirming.set(null);
    this.panel.set(panel);
  }

  protected closePanel(): void {
    this.panel.set(null);
  }

  protected setName(name: string): void {
    this.form.update((f) => ({ ...f, name, slug: this.slugTouched() ? f.slug : slugify(name) }));
  }

  protected setSlug(slug: string): void {
    this.slugTouched.set(true);
    this.form.update((f) => ({ ...f, slug: slug.trim().toLowerCase() }));
  }

  protected set(key: 'description' | 'assistant_name' | 'timezone', value: string): void {
    this.form.update((f) => ({ ...f, [key]: value }));
  }

  protected async save(): Promise<void> {
    const panel = this.panel();
    if (!panel || this.saving()) return;
    this.saving.set(true);
    this.panelError.set(null);
    const { name, slug, description, assistant_name, timezone } = this.form();
    try {
      if (panel.mode === 'create') {
        this.created.set(
          await this.api.createCompany({ name, slug, description, assistant_name, timezone }),
        );
      } else {
        const saved = await this.api.updateCompany(panel.company.id, { name, slug, description });
        this.notice.set(`Guardamos los cambios de ${saved.name}.`);
      }
      this.panel.set(null);
      this.tenant.refreshOptions();
      await this.load();
    } catch (error) {
      this.panelError.set(errorMessage(error));
    } finally {
      this.saving.set(false);
    }
  }

  /** Work on this company in Usuarios; `firstAdmin` opens the form with ADMIN ticked. */
  protected async goToUsers(company: Company, firstAdmin = false): Promise<void> {
    this.tenant.choose(company.id);
    await this.router.navigate(['/usuarios'], {
      queryParams: firstAdmin ? { nuevo: 'admin' } : {},
    });
  }

  protected askDeactivate(company: Company): void {
    this.actionError.set(null);
    this.notice.set(null);
    this.created.set(null);
    this.confirming.set(company.id);
  }

  protected async deactivate(company: Company): Promise<void> {
    try {
      await this.api.deactivateCompany(company.id);
      this.confirming.set(null);
      this.notice.set(`${company.name} quedó desactivada: sus usuarios ya no pueden entrar.`);
      this.tenant.refreshOptions();
      await this.load();
    } catch (error) {
      this.actionError.set(errorMessage(error));
    }
  }
}
