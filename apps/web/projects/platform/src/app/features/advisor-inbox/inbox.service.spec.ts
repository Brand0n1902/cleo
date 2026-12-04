import { HttpParams, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { TenantContext } from '../../core/tenant-context';
import { InboxService, elapsed } from './inbox.service';

describe('InboxService', () => {
  let service: InboxService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: TenantContext,
          useValue: { withTenant: (params: HttpParams) => params.set('tenant_id', 'tenant-9') },
        },
      ],
    });
    service = TestBed.inject(InboxService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('lists a tab of the chosen company', () => {
    void service.list('callbacks');

    const request = http.expectOne((r) => r.url === '/api/platform/inbox/handoffs');
    expect(request.request.params.get('tab')).toBe('callbacks');
    expect(request.request.params.get('tenant_id')).toBe('tenant-9');
  });

  it('asks only for the messages after the last seq', () => {
    void service.detail('h-1', 7);

    const request = http.expectOne((r) => r.url === '/api/platform/inbox/handoffs/h-1');
    expect(request.request.params.get('after_seq')).toBe('7');
  });

  it('sends the reply, the outcome and the availability', () => {
    void service.reply('h-1', 'Hola');
    void service.close('h-1', 'RESOLVED');
    void service.setAvailability(false);

    expect(
      http.expectOne((r) => r.url === '/api/platform/inbox/handoffs/h-1/messages').request.body,
    ).toEqual({ text: 'Hola' });
    expect(
      http.expectOne((r) => r.url === '/api/platform/inbox/handoffs/h-1/close').request.body,
    ).toEqual({ outcome: 'RESOLVED' });
    const availability = http.expectOne((r) => r.url === '/api/platform/inbox/availability');
    expect(availability.request.method).toBe('PUT');
    expect(availability.request.body).toEqual({ is_available: false });
  });
});

describe('elapsed', () => {
  const now = new Date('2026-12-07T10:00:00Z').getTime();

  it('reads as a short relative time', () => {
    expect(elapsed('2026-12-07T09:59:40Z', now)).toBe('hace un momento');
    expect(elapsed('2026-12-07T09:56:00Z', now)).toBe('hace 4 min');
    expect(elapsed('2026-12-07T07:55:00Z', now)).toBe('hace 2 h 5 min');
  });
});
