import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import type { Role } from '../../core/auth.service';
import { TenantContext } from '../../core/tenant-context';

export interface DocumentType {
  code: string;
  name: string;
}

export interface PlatformUser {
  id: string;
  first_name: string;
  paternal_surname: string;
  maternal_surname: string | null;
  full_name: string;
  document_type: string;
  document_number: string;
  email: string;
  roles: Role[];
  is_available: boolean;
  last_login_at: string | null;
}

export interface UserForm {
  first_name: string;
  paternal_surname: string;
  maternal_surname: string | null;
  document_type: string;
  document_number: string;
  email: string;
  roles: Role[];
}

export interface Company {
  id: string;
  name: string;
  slug: string;
  description: string;
  assistant_name: string;
  timezone: string;
  user_count: number;
  created_at: string;
}

export interface CompanyForm {
  name: string;
  slug: string;
  description: string;
}

export interface NewCompanyForm extends CompanyForm {
  assistant_name: string;
  timezone: string;
}

export const ROLE_LABELS: Record<Role, string> = {
  OWNER: 'Owner',
  ADMIN: 'Administrador',
  SUPERVISOR: 'Supervisor',
  ADVISOR: 'Asesor',
};

const BASE = '/api/platform';

/** Calls of the Usuarios and Empresas screens. `team`: Cléo's team instead of a company. */
@Injectable({ providedIn: 'root' })
export class AdminApi {
  private readonly http = inject(HttpClient);
  private readonly tenant = inject(TenantContext);

  private scope(team: boolean): HttpParams {
    return team ? new HttpParams().set('team', 'true') : this.tenant.withTenant();
  }

  documentTypes(): Promise<DocumentType[]> {
    return firstValueFrom(this.http.get<DocumentType[]>(`${BASE}/document-types`));
  }

  listUsers(team: boolean): Promise<PlatformUser[]> {
    return firstValueFrom(
      this.http.get<PlatformUser[]>(`${BASE}/users`, { params: this.scope(team) }),
    );
  }

  createUser(team: boolean, body: UserForm & { password: string }): Promise<PlatformUser> {
    return firstValueFrom(
      this.http.post<PlatformUser>(`${BASE}/users`, body, { params: this.scope(team) }),
    );
  }

  updateUser(id: string, body: UserForm): Promise<PlatformUser> {
    return firstValueFrom(this.http.put<PlatformUser>(`${BASE}/users/${id}`, body));
  }

  setPassword(id: string, password: string): Promise<unknown> {
    return firstValueFrom(this.http.put(`${BASE}/users/${id}/password`, { password }));
  }

  deactivateUser(id: string): Promise<unknown> {
    return firstValueFrom(this.http.delete(`${BASE}/users/${id}`));
  }

  listCompanies(): Promise<Company[]> {
    return firstValueFrom(this.http.get<Company[]>(`${BASE}/companies`));
  }

  createCompany(body: NewCompanyForm): Promise<Company> {
    return firstValueFrom(this.http.post<Company>(`${BASE}/companies`, body));
  }

  updateCompany(id: string, body: CompanyForm): Promise<Company> {
    return firstValueFrom(this.http.put<Company>(`${BASE}/companies/${id}`, body));
  }

  deactivateCompany(id: string): Promise<unknown> {
    return firstValueFrom(this.http.delete(`${BASE}/companies/${id}`));
  }
}

/** Case- and accent-insensitive "contains", for the search boxes. */
export function matches(query: string, ...fields: string[]): boolean {
  const plain = (text: string) => text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  const wanted = plain(query.trim());
  return !wanted || fields.some((field) => plain(field).includes(wanted));
}
