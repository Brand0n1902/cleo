import { signal, computed } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter, Router } from '@angular/router';
import { AuthService, Me, Role } from '../../core/auth.service';
import { Shell } from './shell';

const advisor: Me = {
  id: 'u1',
  full_name: 'Diego Quispe',
  email: 'asesor@cobranzasdemo.example',
  tenant: { id: 't1', name: 'Cobranzas Demo', slug: 'cobranzas-demo' },
  roles: ['ADVISOR'],
};

describe('Shell', () => {
  const logout = vi.fn().mockResolvedValue(undefined);

  beforeEach(async () => {
    const me = signal<Me | null>(advisor);
    await TestBed.configureTestingModule({
      imports: [Shell],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: AuthService,
          useValue: {
            me,
            roles: computed(() => new Set<Role>(me()?.roles ?? [])),
            isOwner: computed(() => false),
            logout,
          },
        },
      ],
    }).compileComponents();
  });

  it('shows the user, their company and no owner-only selector', async () => {
    const fixture = TestBed.createComponent(Shell);
    await fixture.whenStable();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';

    expect(text).toContain('Diego Quispe');
    expect(text).toContain('Cobranzas Demo');
    expect((fixture.nativeElement as HTMLElement).querySelector('select')).toBeNull();
  });

  it('logs out and replaces the history entry', async () => {
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    const fixture = TestBed.createComponent(Shell);
    await fixture.whenStable();

    const button = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('button'),
    ).find((b) => b.textContent?.includes('Cerrar sesión'))!;
    button.click();
    await fixture.whenStable();

    expect(logout).toHaveBeenCalled();
    expect(navigate).toHaveBeenCalledWith('/login', { replaceUrl: true });
  });
});
