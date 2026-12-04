import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { AuthService, errorMessage } from '../../../core/auth.service';

@Component({
  selector: 'cleo-login',
  imports: [FormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './login.html',
})
export class Login {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);

  protected readonly email = signal('');
  protected readonly password = signal('');
  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);

  protected async submit(): Promise<void> {
    if (this.loading()) return;
    this.loading.set(true);
    this.error.set(null);
    try {
      await this.auth.login(this.email().trim(), this.password());
      const back = this.route.snapshot.queryParamMap.get('volver');
      // Only internal paths: never redirect to another site.
      await this.router.navigateByUrl(back?.startsWith('/') ? back : '/inicio');
    } catch (error) {
      this.error.set(errorMessage(error, 'No pudimos conectar. Inténtalo de nuevo.'));
      this.password.set('');
    } finally {
      this.loading.set(false);
    }
  }
}
