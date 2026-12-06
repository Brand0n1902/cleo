import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { AuthService } from '../../../core/auth.service';
import { Login } from './login';

describe('Login', () => {
  let login: ReturnType<typeof vi.fn>;

  beforeEach(async () => {
    login = vi.fn();
    await TestBed.configureTestingModule({
      imports: [Login],
      providers: [provideRouter([]), { provide: AuthService, useValue: { login } }],
    }).compileComponents();
  });

  async function fillAndSubmit(email: string, password: string): Promise<HTMLElement> {
    const fixture = TestBed.createComponent(Login);
    const element = fixture.nativeElement as HTMLElement;
    await fixture.whenStable();
    const [emailInput, passwordInput] = Array.from(element.querySelectorAll('input'));
    emailInput.value = email;
    emailInput.dispatchEvent(new Event('input'));
    passwordInput.value = password;
    passwordInput.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    element.querySelector('form')!.dispatchEvent(new Event('submit'));
    await fixture.whenStable();
    fixture.detectChanges();
    await fixture.whenStable();
    return element;
  }

  it('shows the error, keeps the email and clears the password', async () => {
    login.mockRejectedValue(
      new HttpErrorResponse({ status: 401, error: { detail: 'Correo o contraseña incorrectos.' } }),
    );

    const element = await fillAndSubmit('ana@cobranzasdemo.example', 'mala');
    const [emailInput, passwordInput] = Array.from(element.querySelectorAll('input'));

    expect(element.querySelector('[role="alert"]')?.textContent).toContain(
      'Correo o contraseña incorrectos.',
    );
    expect(emailInput.value).toBe('ana@cobranzasdemo.example');
    expect(passwordInput.value).toBe('');
  });

  it('goes home after a successful login', async () => {
    login.mockResolvedValue(undefined);
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);

    await fillAndSubmit('ana@cobranzasdemo.example', 'buena');

    expect(login).toHaveBeenCalledWith('ana@cobranzasdemo.example', 'buena');
    expect(navigate).toHaveBeenCalledWith('/inicio');
  });
});
