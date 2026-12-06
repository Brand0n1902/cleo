import { ChangeDetectionStrategy, Component, signal } from '@angular/core';
import { OrderedList } from './ordered-list';
import { ProfileForm } from './profile-form';
import { ListConfig } from './tenant-settings.service';

type Tab = 'profile' | 'faq' | 'payment-methods';

const FAQ: ListConfig = {
  path: 'faq',
  fields: ['question', 'answer'],
  labels: {
    title: 'Pregunta',
    body: 'Respuesta',
    add: 'Agregar pregunta',
    empty:
      'Aún no tienes preguntas frecuentes. Agrega las dudas que más te hacen tus clientes, como cómo registrarse o cómo pagar, y Cléo las responderá.',
    added: 'Pregunta agregada.',
    deleted: 'Pregunta borrada.',
  },
};

const PAYMENT_METHODS: ListConfig = {
  path: 'payment-methods',
  fields: ['name', 'instructions'],
  labels: {
    title: 'Medio de pago',
    body: 'Cómo pagar',
    add: 'Agregar medio de pago',
    empty:
      'Aún no tienes medios de pago. Cléo no ofrecerá dónde pagar hasta que agregues al menos uno.',
    added: 'Medio de pago agregado.',
    deleted: 'Medio de pago borrado.',
  },
};

/** «Mi empresa»: what Cléo says on the company's behalf, in three tabs. */
@Component({
  selector: 'cleo-tenant-settings',
  imports: [ProfileForm, OrderedList],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1 class="text-2xl font-semibold">Mi empresa</h1>
    <p class="mt-1 text-text-muted">Lo que Cléo dice en nombre de tu empresa.</p>

    <div
      class="-mx-4 mt-6 flex gap-1 overflow-x-auto border-b border-border px-4 md:mx-0 md:px-0"
      role="tablist"
      aria-label="Secciones de Mi empresa"
    >
      @for (tab of tabs; track tab.id) {
        <button
          class="h-11 shrink-0 border-b-2 px-3 text-sm font-medium whitespace-nowrap"
          [class]="
            active() === tab.id ? 'border-primary text-text' : 'border-transparent text-text-muted'
          "
          type="button"
          role="tab"
          [id]="'tab-' + tab.id"
          [attr.aria-selected]="active() === tab.id"
          [attr.aria-controls]="'panel-' + tab.id"
          (click)="active.set(tab.id)"
        >
          {{ tab.label }}
        </button>
      }
    </div>

    <section
      class="mt-6"
      role="tabpanel"
      [id]="'panel-' + active()"
      [attr.aria-labelledby]="'tab-' + active()"
    >
      @switch (active()) {
        @case ('profile') {
          <cleo-profile-form />
        }
        @case ('faq') {
          <cleo-ordered-list [config]="faq" />
        }
        @case ('payment-methods') {
          <cleo-ordered-list [config]="paymentMethods" />
        }
      }
    </section>
  `,
})
export class TenantSettings {
  protected readonly tabs: readonly { id: Tab; label: string }[] = [
    { id: 'profile', label: 'Perfil y chat' },
    { id: 'faq', label: 'Preguntas frecuentes' },
    { id: 'payment-methods', label: 'Medios de pago' },
  ];
  protected readonly active = signal<Tab>('profile');
  protected readonly faq = FAQ;
  protected readonly paymentMethods = PAYMENT_METHODS;
}
