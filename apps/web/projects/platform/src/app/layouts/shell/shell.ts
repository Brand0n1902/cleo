import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
} from '@angular/core';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { AuthService, TenantSummary } from '../../core/auth.service';
import { navFor } from '../../core/navigation';
import { TenantContext } from '../../core/tenant-context';
import { Icon } from '../../shared/ui/icon';

@Component({
  selector: 'cleo-shell',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, Icon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './shell.html',
})
export class Shell {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
  protected readonly auth = inject(AuthService);
  protected readonly tenant = inject(TenantContext);

  protected readonly nav = computed(() => navFor(this.auth.roles()));
  protected readonly tenantOptions = signal<TenantSummary[]>([]);
  protected readonly companyName = computed(() => {
    const me = this.auth.me();
    // The owner belongs to Cléo's team; the company they work on shows in the selector.
    return me?.tenant?.name ?? 'Equipo de Cléo';
  });

  constructor() {
    effect(() => {
      this.tenant.optionsVersion(); // reload after companies change
      if (this.auth.isOwner()) void this.loadTenantOptions();
    });
  }

  protected chooseTenant(tenantId: string): void {
    this.tenant.choose(tenantId || null);
  }

  protected async logout(): Promise<void> {
    await this.auth.logout();
    // replaceUrl: "back" does not return to a screen of the closed session.
    await this.router.navigateByUrl('/login', { replaceUrl: true });
  }

  private async loadTenantOptions(): Promise<void> {
    this.http.get<TenantSummary[]>('/api/platform/tenants/options').subscribe((options) => {
      this.tenantOptions.set(options);
      const chosen = this.tenant.tenantId();
      if (!options.some((option) => option.id === chosen)) {
        this.tenant.choose(options[0]?.id ?? null);
      }
    });
  }
}
