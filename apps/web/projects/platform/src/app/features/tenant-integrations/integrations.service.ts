import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { TenantContext } from '../../core/tenant-context';

export interface CompanyApi {
  visibility: 'PUBLIC' | 'PRIVATE';
  method: string;
  url: string;
  auth_type: 'api_key' | 'bearer';
  auth_header: string | null;
  timeout_seconds: number;
  is_enabled: boolean;
  has_secret: boolean;
  modified_at: string;
}

export interface ToolIntegration {
  tool: string;
  label: string;
  api: CompanyApi | null;
}

export interface ItemError {
  index: number;
  tool: string | null;
  messages: string[];
}

/** A rejected upload: the API's message and, when it could read the items, their errors. */
export interface UploadErrors {
  detail: string;
  errors: ItemError[];
}

const BASE = '/api/platform/integrations';

/** «Integraciones» endpoints, always on the company chosen in TenantContext. */
@Injectable({ providedIn: 'root' })
export class IntegrationsService {
  private readonly http = inject(HttpClient);
  private readonly tenant = inject(TenantContext);

  private get params() {
    return { params: this.tenant.withTenant() };
  }

  list(): Promise<ToolIntegration[]> {
    return firstValueFrom(this.http.get<ToolIntegration[]>(BASE, this.params));
  }

  upload(json: unknown): Promise<{ saved: string[] }> {
    return firstValueFrom(this.http.post<{ saved: string[] }>(`${BASE}/upload`, json, this.params));
  }

  setEnabled(tool: string, isEnabled: boolean): Promise<CompanyApi> {
    return firstValueFrom(
      this.http.patch<CompanyApi>(`${BASE}/${tool}`, { is_enabled: isEnabled }, this.params),
    );
  }

  remove(tool: string): Promise<unknown> {
    return firstValueFrom(this.http.delete(`${BASE}/${tool}`, this.params));
  }

  template(): Promise<unknown> {
    return firstValueFrom(this.http.get<unknown>(`${BASE}/template`, this.params));
  }
}

/** The per-item errors of a 422 upload, if the error is one. */
export function uploadErrors(error: unknown): UploadErrors | null {
  if (
    error instanceof HttpErrorResponse &&
    error.status === 422 &&
    typeof error.error?.detail === 'string'
  ) {
    return { detail: error.error.detail, errors: error.error.errors ?? [] };
  }
  return null;
}
