import { HttpParams } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { AuthService } from './auth.service';

const STORAGE_KEY = 'cleo.ownerTenantId';

/**
 * The company the screens work on: the user's own, or the one the owner chose (remembered in
 * this browser). Company endpoints receive it through `withTenant()`.
 */
@Injectable({ providedIn: 'root' })
export class TenantContext {
  private readonly auth = inject(AuthService);
  private readonly chosen = signal<string | null>(readStored());

  readonly tenantId = computed(() =>
    this.auth.isOwner() ? this.chosen() : (this.auth.me()?.tenant?.id ?? null),
  );

  choose(tenantId: string | null): void {
    this.chosen.set(tenantId);
    try {
      if (tenantId) localStorage.setItem(STORAGE_KEY, tenantId);
      else localStorage.removeItem(STORAGE_KEY);
    } catch {
      // Storage may be unavailable (private mode): the choice lasts until reload.
    }
  }

  /** Bumped after a company is created, renamed or deactivated: the shell reloads its list. */
  readonly optionsVersion = signal(0);

  refreshOptions(): void {
    this.optionsVersion.update((version) => version + 1);
  }

  /** Query params for a company endpoint: adds tenant_id only for the owner. */
  withTenant(params: HttpParams = new HttpParams()): HttpParams {
    const tenantId = this.chosen();
    return this.auth.isOwner() && tenantId ? params.set('tenant_id', tenantId) : params;
  }
}

function readStored(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}
