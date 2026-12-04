import { TestBed } from '@angular/core/testing';
import { ActivatedRouteSnapshot, Router, RouterStateSnapshot, UrlTree } from '@angular/router';
import { provideRouter } from '@angular/router';
import { authGuard } from './auth.guard';
import { AuthService, Me, Role } from './auth.service';

function setup(me: Me | null): void {
  const roles = new Set<Role>(me?.roles ?? []);
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      {
        provide: AuthService,
        useValue: {
          loadMe: async () => me,
          hasAnyRole: (allowed: readonly Role[]) => allowed.some((role) => roles.has(role)),
        },
      },
    ],
  });
}

async function run(roles?: Role[], url = '/integraciones'): Promise<boolean | UrlTree> {
  const route = { data: roles ? { roles } : {} } as unknown as ActivatedRouteSnapshot;
  const state = { url } as RouterStateSnapshot;
  return (await TestBed.runInInjectionContext(() => authGuard(route, state))) as boolean | UrlTree;
}

const advisor: Me = {
  id: 'u1',
  full_name: 'Diego Quispe',
  email: 'asesor@cobranzasdemo.example',
  tenant: { id: 't1', name: 'Cobranzas Demo', slug: 'cobranzas-demo' },
  roles: ['ADVISOR'],
};

describe('authGuard', () => {
  it('sends a visitor without a session to the login and remembers where they were going', async () => {
    setup(null);
    const result = await run(undefined, '/bandeja');

    expect(TestBed.inject(Router).serializeUrl(result as UrlTree)).toBe('/login?volver=%2Fbandeja');
  });

  it('sends a user without the role home', async () => {
    setup(advisor);
    const result = await run(['ADMIN', 'OWNER']);

    expect(TestBed.inject(Router).serializeUrl(result as UrlTree)).toBe('/inicio');
  });

  it('lets through a user with the role', async () => {
    setup(advisor);

    expect(await run(['ADVISOR'])).toBe(true);
  });
});
