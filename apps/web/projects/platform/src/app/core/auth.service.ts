import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

export type Role = 'OWNER' | 'ADMIN' | 'SUPERVISOR' | 'ADVISOR';

export interface TenantSummary {
  id: string;
  name: string;
  slug: string;
}

export interface Me {
  id: string;
  full_name: string;
  email: string;
  tenant: TenantSummary | null;
  roles: Role[];
}

/** The signed-in user. The session lives in an httpOnly cookie the browser sends by itself. */
@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly current = signal<Me | null>(null);
  private loaded = false;

  readonly me = this.current.asReadonly();
  readonly roles = computed(() => new Set<Role>(this.current()?.roles ?? []));
  readonly isOwner = computed(() => this.roles().has('OWNER'));

  hasAnyRole(roles: readonly Role[]): boolean {
    return roles.some((role) => this.roles().has(role));
  }

  /** Loads the session once per page load; later calls reuse it. */
  async loadMe(): Promise<Me | null> {
    if (!this.loaded) {
      try {
        this.current.set(await firstValueFrom(this.http.get<Me>('/api/platform/auth/me')));
      } catch {
        this.current.set(null);
      }
      this.loaded = true;
    }
    return this.current();
  }

  async login(email: string, password: string): Promise<void> {
    this.current.set(
      await firstValueFrom(this.http.post<Me>('/api/platform/auth/login', { email, password })),
    );
    this.loaded = true;
  }

  async logout(): Promise<void> {
    try {
      await firstValueFrom(this.http.post('/api/platform/auth/logout', null));
    } finally {
      this.current.set(null);
      this.loaded = true;
    }
  }
}

/** The message the API sends in `detail`, or a generic one. */
export function errorMessage(
  error: unknown,
  fallback = 'Algo salió mal. Inténtalo de nuevo.',
): string {
  if (error instanceof HttpErrorResponse && typeof error.error?.detail === 'string') {
    return error.error.detail;
  }
  return fallback;
}
