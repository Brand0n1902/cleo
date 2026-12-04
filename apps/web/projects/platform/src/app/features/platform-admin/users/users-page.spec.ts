import { HttpErrorResponse } from '@angular/common/http';
import { computed, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AuthService, Me, Role } from '../../../core/auth.service';
import { AdminApi, PlatformUser } from '../admin-api';
import { UsersPage } from './users-page';

const admin: Me = {
  id: 'u-admin',
  full_name: 'Andrés Salinas Mora',
  email: 'admin@cobranzasdemo.example',
  tenant: { id: 't1', name: 'Cobranzas Demo', slug: 'cobranzas-demo' },
  roles: ['ADMIN'],
};

function person(id: string, name: string, roles: Role[]): PlatformUser {
  return {
    id,
    first_name: name.split(' ')[0],
    paternal_surname: name.split(' ')[1],
    maternal_surname: null,
    full_name: name,
    document_type: 'DNI',
    document_number: '70000004',
    email: `${id}@cobranzasdemo.example`,
    roles,
    is_available: true,
    last_login_at: null,
  };
}

describe('UsersPage', () => {
  let api: Record<keyof AdminApi, ReturnType<typeof vi.fn>>;

  beforeEach(async () => {
    window.confirm = vi.fn();
    api = {
      documentTypes: vi.fn().mockResolvedValue([{ code: 'DNI', name: 'DNI' }]),
      listUsers: vi.fn(),
      createUser: vi.fn(),
      updateUser: vi.fn(),
      setPassword: vi.fn(),
      deactivateUser: vi.fn().mockResolvedValue(null),
    } as unknown as Record<keyof AdminApi, ReturnType<typeof vi.fn>>;
    const me = signal<Me | null>(admin);
    await TestBed.configureTestingModule({
      imports: [UsersPage],
      providers: [
        provideRouter([]),
        { provide: AdminApi, useValue: api },
        {
          provide: AuthService,
          useValue: {
            me,
            roles: computed(() => new Set<Role>(me()?.roles ?? [])),
            isOwner: computed(() => false),
          },
        },
      ],
    }).compileComponents();
  });

  async function render(nuevo?: string): Promise<ComponentFixture<UsersPage>> {
    const fixture = TestBed.createComponent(UsersPage);
    if (nuevo) fixture.componentRef.setInput('nuevo', nuevo);
    await fixture.whenStable();
    fixture.detectChanges();
    await fixture.whenStable();
    return fixture;
  }

  function button(element: HTMLElement, text: string): HTMLButtonElement {
    return Array.from(element.querySelectorAll('button')).find((b) =>
      b.textContent?.includes(text),
    )!;
  }

  it('asks to confirm in the same row before deactivating, without window.confirm', async () => {
    api['listUsers'].mockResolvedValue([
      person('u-admin', 'Andrés Salinas', ['ADMIN']),
      person('u2', 'Diego Quispe', ['ADVISOR']),
    ]);
    const fixture = await render();
    const element = fixture.nativeElement as HTMLElement;

    // Nobody deactivates themselves: only Diego has the button (in the table and in the card).
    expect(
      Array.from(element.querySelectorAll('button')).filter(
        (b) => b.textContent?.trim() === 'Desactivar',
      ),
    ).toHaveLength(2);
    button(element, 'Desactivar').click();
    await fixture.whenStable();

    expect(element.textContent).toContain('¿Desactivar a Diego? Ya no podrá entrar.');
    expect(api['deactivateUser']).not.toHaveBeenCalled();
    button(element, 'Sí, desactivar').click();
    await fixture.whenStable();

    expect(api['deactivateUser']).toHaveBeenCalledWith('u2');
    expect(window.confirm).not.toHaveBeenCalled();
  });

  it('invites to create the first administrator when the company has no users', async () => {
    api['listUsers'].mockResolvedValue([]);
    const element = (await render()).nativeElement as HTMLElement;

    expect(element.textContent).toContain('Esta empresa aún no tiene usuarios');
    expect(button(element, 'Crear administrador')).toBeTruthy();
  });

  it('opens the form with ADMIN ticked when arriving from a new company', async () => {
    api['listUsers'].mockResolvedValue([]);
    const element = (await render('admin')).nativeElement as HTMLElement;

    const dialog = element.querySelector('[role="dialog"]')!;
    expect(dialog.textContent).toContain('Nuevo usuario');
    const adminRole = Array.from(dialog.querySelectorAll('button[aria-pressed]')).find((b) =>
      b.textContent?.includes('Administrador'),
    );
    expect(adminRole?.getAttribute('aria-pressed')).toBe('true');
  });

  it('shows a repeated email error inside the panel and keeps it open', async () => {
    api['listUsers'].mockResolvedValue([]);
    api['createUser'].mockRejectedValue(
      new HttpErrorResponse({
        status: 409,
        error: { detail: 'Ya existe un usuario con ese correo.' },
      }),
    );
    const fixture = await render('admin');
    const element = fixture.nativeElement as HTMLElement;
    const values: Record<string, string> = {
      first_name: 'Lucía',
      paternal_surname: 'Torres',
      document_number: '12345678',
      email: 'lucia@cobranzasdemo.example',
      password: 'una-clave-larga',
    };
    for (const [name, value] of Object.entries(values)) {
      const input = element.querySelector<HTMLInputElement>(`input[name="${name}"]`)!;
      input.value = value;
      input.dispatchEvent(new Event('input'));
    }
    await fixture.whenStable();
    element.querySelector('form')!.dispatchEvent(new Event('submit'));
    await fixture.whenStable();
    fixture.detectChanges();

    expect(api['createUser']).toHaveBeenCalledWith(
      false,
      expect.objectContaining({ email: 'lucia@cobranzasdemo.example', roles: ['ADMIN'] }),
    );
    expect(element.querySelector('[role="dialog"] [role="alert"]')?.textContent).toContain(
      'Ya existe un usuario con ese correo.',
    );
  });
});
