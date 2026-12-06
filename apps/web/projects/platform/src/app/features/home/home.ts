import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { navFor } from '../../core/navigation';
import { Icon } from '../../shared/ui/icon';

@Component({
  selector: 'cleo-home',
  imports: [RouterLink, Icon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1 class="text-2xl font-semibold">Hola, {{ firstName() }}</h1>
    <p class="mt-1 text-text-muted">¿Qué quieres hacer hoy?</p>

    <div class="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      @for (item of sections(); track item.path) {
        <a
          class="flex min-h-20 items-center gap-3 rounded-xl border border-accent/25 bg-accent-soft/40 p-4 shadow-[0_8px_24px_rgb(11_18_32/0.08)] inset-shadow-2xs inset-shadow-white/70 transition-colors hover:border-accent/40 hover:bg-accent-soft/70 dark:shadow-none dark:inset-shadow-white/10"
          [routerLink]="item.path"
        >
          <span
            class="flex h-10 w-10 items-center justify-center rounded-[10px] bg-bg text-on-accent-soft"
          >
            <cleo-icon [name]="item.icon" />
          </span>
          <span class="font-medium">{{ item.label }}</span>
        </a>
      } @empty {
        <p class="text-text-muted">Aún no hay secciones disponibles para tu rol.</p>
      }
    </div>
  `,
})
export class Home {
  private readonly auth = inject(AuthService);
  protected readonly firstName = computed(() => this.auth.me()?.full_name.split(' ')[0] ?? '');
  protected readonly sections = computed(() =>
    navFor(this.auth.roles()).filter((item) => item.path !== '/inicio'),
  );
}
