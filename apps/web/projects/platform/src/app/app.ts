import { Component, DestroyRef, inject } from '@angular/core';
import { DOCUMENT } from '@angular/common';
import { RouterOutlet } from '@angular/router';

@Component({
  imports: [RouterOutlet],
  selector: 'cleo-root',
  templateUrl: './app.html',
})
export class App {
  constructor() {
    // Follow the system color scheme (docs/diseno.md §6: a manual selector can come later).
    const root = inject(DOCUMENT).documentElement;
    const query = window.matchMedia('(prefers-color-scheme: dark)');
    const apply = (): void => {
      root.classList.toggle('dark', query.matches);
    };
    apply();
    query.addEventListener('change', apply);
    inject(DestroyRef).onDestroy(() => query.removeEventListener('change', apply));
  }
}
