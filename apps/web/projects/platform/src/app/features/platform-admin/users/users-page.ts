import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { AuthService, Role, errorMessage } from '../../../core/auth.service';
import { TenantContext } from '../../../core/tenant-context';
import { Icon } from '../../../shared/ui/icon';
import { AdminApi, DocumentType, PlatformUser, ROLE_LABELS, UserForm, matches } from '../admin-api';
import { SidePanel } from '../side-panel';

type Panel =
  | { mode: 'create' }
  | { mode: 'edit'; user: PlatformUser }
  | { mode: 'password'; user: PlatformUser };

export const COMPANY_ROLES: { code: Role; hint: string }[] = [
  { code: 'ADMIN', hint: 'Gestiona usuarios y configura a Cléo' },
  { code: 'SUPERVISOR', hint: 'Ve el dashboard y la bandeja' },
  { code: 'ADVISOR', hint: 'Atiende los casos derivados' },
];

export const MIN_PASSWORD = 10;

function emptyForm(roles: Role[] = []): UserForm {
  return {
    first_name: '',
    paternal_surname: '',
    maternal_surname: '',
    document_type: 'DNI',
    document_number: '',
    email: '',
    roles,
  };
}

const lastLogin = new Intl.DateTimeFormat('es-PE', { dateStyle: 'medium', timeStyle: 'short' });

@Component({
  selector: 'cleo-users-page',
  imports: [FormsModule, NgTemplateOutlet, Icon, SidePanel],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './users-page.html',
})
export class UsersPage implements OnInit {
  private readonly api = inject(AdminApi);
  private readonly router = inject(Router);
  protected readonly auth = inject(AuthService);
  private readonly tenant = inject(TenantContext);

  /** `?nuevo=admin`: arrive from a new company to create its first administrator. */
  readonly nuevo = input<string | undefined>();

  protected readonly team = signal(false);
  protected readonly users = signal<PlatformUser[] | null>(null);
  protected readonly loadError = signal<string | null>(null);
  protected readonly query = signal('');
  protected readonly documentTypes = signal<DocumentType[]>([]);
  protected readonly notice = signal<string | null>(null);
  protected readonly confirming = signal<string | null>(null);
  protected readonly actionError = signal<string | null>(null);

  protected readonly panel = signal<Panel | null>(null);
  protected readonly form = signal<UserForm>(emptyForm());
  protected readonly password = signal('');
  protected readonly saving = signal(false);
  protected readonly panelError = signal<string | null>(null);

  protected readonly roleLabels = ROLE_LABELS;
  protected readonly companyRoles = COMPANY_ROLES;
  protected readonly minPassword = MIN_PASSWORD;

  protected readonly hasScope = computed(() => this.team() || this.tenant.tenantId() !== null);
  protected readonly filtered = computed(() =>
    (this.users() ?? []).filter((u) =>
      matches(this.query(), u.full_name, u.email, u.document_number),
    ),
  );
  protected readonly editingSelf = computed(() => {
    const panel = this.panel();
    return panel?.mode === 'edit' && panel.user.id === this.auth.me()?.id;
  });
  protected readonly formValid = computed(() => {
    const f = this.form();
    const filled = [f.first_name, f.paternal_surname, f.document_number, f.email].every((v) =>
      v.trim(),
    );
    const roles = this.team() || f.roles.length > 0;
    const password = this.panel()?.mode !== 'create' || this.password().length >= MIN_PASSWORD;
    return filled && roles && password;
  });

  constructor() {
    // Reload when the owner picks another company or switches to Cléo's team.
    effect(() => {
      const ready = this.hasScope();
      this.tenant.tenantId();
      this.team();
      untracked(() => {
        this.users.set(null);
        this.confirming.set(null);
        if (ready) void this.load();
      });
    });
  }

  ngOnInit(): void {
    void this.api
      .documentTypes()
      .then((types) => this.documentTypes.set(types))
      .catch(() => this.documentTypes.set([{ code: 'DNI', name: 'DNI' }]));
    if (this.nuevo() === 'admin') {
      this.openCreate(['ADMIN']);
      void this.router.navigate([], { queryParams: { nuevo: null }, replaceUrl: true });
    }
  }

  protected async load(): Promise<void> {
    this.loadError.set(null);
    try {
      this.users.set(await this.api.listUsers(this.team()));
    } catch (error) {
      this.loadError.set(errorMessage(error, 'No pudimos cargar los usuarios.'));
    }
  }

  protected showTeam(team: boolean): void {
    this.notice.set(null);
    this.team.set(team);
  }

  protected roleLabel(role: Role): string {
    return ROLE_LABELS[role];
  }

  protected isMe(user: PlatformUser): boolean {
    return user.id === this.auth.me()?.id;
  }

  protected lastLogin(user: PlatformUser): string {
    return user.last_login_at ? lastLogin.format(new Date(user.last_login_at)) : 'Nunca';
  }

  protected documentName(code: string): string {
    return this.documentTypes().find((t) => t.code === code)?.name ?? code;
  }

  protected openCreate(roles: Role[] = []): void {
    this.form.set(emptyForm(roles));
    this.password.set('');
    this.openPanel({ mode: 'create' });
  }

  protected openEdit(user: PlatformUser): void {
    this.form.set({
      first_name: user.first_name,
      paternal_surname: user.paternal_surname,
      maternal_surname: user.maternal_surname ?? '',
      document_type: user.document_type,
      document_number: user.document_number,
      email: user.email,
      roles: [...user.roles],
    });
    this.openPanel({ mode: 'edit', user });
  }

  protected openPassword(user: PlatformUser): void {
    this.password.set('');
    this.openPanel({ mode: 'password', user });
  }

  private openPanel(panel: Panel): void {
    this.panelError.set(null);
    this.notice.set(null);
    this.confirming.set(null);
    this.panel.set(panel);
  }

  protected closePanel(): void {
    this.panel.set(null);
  }

  protected set<K extends keyof UserForm>(key: K, value: UserForm[K]): void {
    this.form.update((form) => ({ ...form, [key]: value }));
  }

  protected toggleRole(role: Role): void {
    this.form.update((form) => ({
      ...form,
      roles: form.roles.includes(role)
        ? form.roles.filter((r) => r !== role)
        : [...form.roles, role],
    }));
  }

  protected async save(): Promise<void> {
    const panel = this.panel();
    if (!panel || this.saving()) return;
    this.saving.set(true);
    this.panelError.set(null);
    const body: UserForm = {
      ...this.form(),
      maternal_surname: this.form().maternal_surname?.trim() || null,
    };
    try {
      if (panel.mode === 'create') {
        const created = await this.api.createUser(this.team(), {
          ...body,
          password: this.password(),
        });
        this.notice.set(`${created.full_name} ya puede entrar con su correo y esa contraseña.`);
      } else if (panel.mode === 'edit') {
        const saved = await this.api.updateUser(panel.user.id, body);
        this.notice.set(`Guardamos los cambios de ${saved.full_name}.`);
      } else {
        await this.api.setPassword(panel.user.id, this.password());
        this.notice.set(`${panel.user.full_name} ya debe entrar con la contraseña nueva.`);
      }
      this.panel.set(null);
      await this.load();
    } catch (error) {
      this.panelError.set(errorMessage(error));
    } finally {
      this.saving.set(false);
    }
  }

  protected askDeactivate(user: PlatformUser): void {
    this.actionError.set(null);
    this.notice.set(null);
    this.confirming.set(user.id);
  }

  protected async deactivate(user: PlatformUser): Promise<void> {
    try {
      await this.api.deactivateUser(user.id);
      this.confirming.set(null);
      this.notice.set(`${user.full_name} ya no puede entrar a la plataforma.`);
      await this.load();
    } catch (error) {
      this.actionError.set(errorMessage(error));
    }
  }
}
