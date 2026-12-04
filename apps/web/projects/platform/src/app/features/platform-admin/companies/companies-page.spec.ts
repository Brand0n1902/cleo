import { computed, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { AuthService, Me, Role } from '../../../core/auth.service';
import { TenantContext } from '../../../core/tenant-context';
import { AdminApi, Company } from '../admin-api';
import { CompaniesPage, slugify } from './companies-page';

const owner: Me = {
  id: 'o1',
  full_name: 'Olivia Paredes Luna',
  email: 'owner@cleo.example',
  tenant: null,
  roles: ['OWNER'],
};

const created: Company = {
  id: 't-new',
  name: 'Recuperos Andinos',
  slug: 'recuperos-andinos',
  description: '',
  assistant_name: 'Cléo',
  timezone: 'America/Lima',
  user_count: 0,
  created_at: '2026-12-04T10:00:00Z',
};

describe('slugify', () => {
  it('follows the API rule', () => {
    expect(slugify('Recuperos Andinos S.A.C.')).toBe('recuperos-andinos-s-a-c');
    expect(slugify('  Cobranzas Ñandú & Cía ')).toBe('cobranzas-nandu-cia');
  });
});

describe('CompaniesPage', () => {
  let api: Record<string, ReturnType<typeof vi.fn>>;

  beforeEach(async () => {
    localStorage.clear();
    api = {
      listCompanies: vi.fn().mockResolvedValue([]),
      createCompany: vi.fn().mockResolvedValue(created),
      updateCompany: vi.fn(),
      deactivateCompany: vi.fn(),
    };
    const me = signal<Me | null>(owner);
    await TestBed.configureTestingModule({
      imports: [CompaniesPage],
      providers: [
        provideRouter([]),
        { provide: AdminApi, useValue: api },
        {
          provide: AuthService,
          useValue: {
            me,
            roles: computed(() => new Set<Role>(me()?.roles ?? [])),
            isOwner: computed(() => true),
          },
        },
      ],
    }).compileComponents();
  });

  it('derives the address from the name, then leads to the first administrator', async () => {
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const context = TestBed.inject(TenantContext);
    const fixture = TestBed.createComponent(CompaniesPage);
    const element = fixture.nativeElement as HTMLElement;
    await fixture.whenStable();
    const button = (text: string) =>
      Array.from(element.querySelectorAll('button')).find((b) => b.textContent?.includes(text))!;

    button('Nueva empresa').click();
    await fixture.whenStable();
    const name = element.querySelector<HTMLInputElement>('input[name="name"]')!;
    name.value = 'Recuperos Andinos';
    name.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    expect(element.querySelector<HTMLInputElement>('input[name="slug"]')!.value).toBe(
      'recuperos-andinos',
    );

    element.querySelector('form')!.dispatchEvent(new Event('submit'));
    await fixture.whenStable();
    fixture.detectChanges();
    expect(api['createCompany']).toHaveBeenCalledWith({
      name: 'Recuperos Andinos',
      slug: 'recuperos-andinos',
      description: '',
      assistant_name: 'Cléo',
      timezone: 'America/Lima',
    });
    expect(context.optionsVersion()).toBe(1);

    button('Crear administrador').click();
    await fixture.whenStable();

    expect(context.tenantId()).toBe('t-new');
    expect(navigate).toHaveBeenCalledWith(['/usuarios'], { queryParams: { nuevo: 'admin' } });
  });
});
