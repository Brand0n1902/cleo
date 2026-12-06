import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom, map } from 'rxjs';
import { TenantContext } from '../../core/tenant-context';

export type Day = 'MON' | 'TUE' | 'WED' | 'THU' | 'FRI' | 'SAT' | 'SUN';

/** One day of service; a day that is not in the list has no service. */
export interface DayHours {
  day: Day;
  opens: string;
  closes: string;
}

export interface CompanyProfile {
  slug: string;
  name: string;
  description: string;
  assistant_name: string;
  chat_color: string;
  timezone: string;
  business_hours: DayHours[];
  phone: string;
  whatsapp: string;
  email: string;
  judicial_contact: string;
}

/** FAQ entries and payment methods share this shape on screen: two texts and an order. */
export interface ListItem {
  id: string;
  title: string;
  body: string;
}

export interface ListConfig {
  path: 'faq' | 'payment-methods';
  /** API field names for the title and the body. */
  fields: readonly [string, string];
  labels: {
    title: string;
    body: string;
    add: string;
    empty: string;
    added: string;
    deleted: string;
  };
}

const BASE = '/api/platform/company';

/** «Mi empresa» endpoints, always on the company chosen in TenantContext. */
@Injectable({ providedIn: 'root' })
export class TenantSettingsService {
  private readonly http = inject(HttpClient);
  private readonly tenant = inject(TenantContext);

  private get params() {
    return { params: this.tenant.withTenant() };
  }

  getProfile(): Promise<CompanyProfile> {
    return firstValueFrom(this.http.get<CompanyProfile>(BASE, this.params));
  }

  saveProfile(profile: Omit<CompanyProfile, 'slug'>): Promise<CompanyProfile> {
    return firstValueFrom(this.http.put<CompanyProfile>(BASE, profile, this.params));
  }

  list(config: ListConfig): Promise<ListItem[]> {
    return firstValueFrom(
      this.http
        .get<Record<string, string>[]>(`${BASE}/${config.path}`, this.params)
        .pipe(map((rows) => rows.map((row) => toItem(config, row)))),
    );
  }

  create(config: ListConfig, title: string, body: string): Promise<ListItem> {
    return firstValueFrom(
      this.http
        .post<Record<string, string>>(
          `${BASE}/${config.path}`,
          toApi(config, title, body),
          this.params,
        )
        .pipe(map((row) => toItem(config, row))),
    );
  }

  update(config: ListConfig, id: string, title: string, body: string): Promise<ListItem> {
    return firstValueFrom(
      this.http
        .put<Record<string, string>>(
          `${BASE}/${config.path}/${id}`,
          toApi(config, title, body),
          this.params,
        )
        .pipe(map((row) => toItem(config, row))),
    );
  }

  remove(config: ListConfig, id: string): Promise<unknown> {
    return firstValueFrom(this.http.delete(`${BASE}/${config.path}/${id}`, this.params));
  }

  reorder(config: ListConfig, ids: string[]): Promise<ListItem[]> {
    return firstValueFrom(
      this.http
        .put<Record<string, string>[]>(`${BASE}/${config.path}/order`, { ids }, this.params)
        .pipe(map((rows) => rows.map((row) => toItem(config, row)))),
    );
  }
}

function toItem(config: ListConfig, row: Record<string, string>): ListItem {
  return { id: row['id'], title: row[config.fields[0]], body: row[config.fields[1]] };
}

function toApi(config: ListConfig, title: string, body: string): Record<string, string> {
  return { [config.fields[0]]: title, [config.fields[1]]: body };
}
