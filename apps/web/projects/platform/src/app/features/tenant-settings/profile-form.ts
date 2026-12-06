import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { errorMessage } from '../../core/auth.service';
import { TenantContext } from '../../core/tenant-context';
import { contrastWithWhite, isHexColor, MIN_CONTRAST } from './contrast';
import { CompanyProfile, Day, DayHours, TenantSettingsService } from './tenant-settings.service';

export const DAYS: readonly { code: Day; label: string }[] = [
  { code: 'MON', label: 'Lunes' },
  { code: 'TUE', label: 'Martes' },
  { code: 'WED', label: 'Miércoles' },
  { code: 'THU', label: 'Jueves' },
  { code: 'FRI', label: 'Viernes' },
  { code: 'SAT', label: 'Sábado' },
  { code: 'SUN', label: 'Domingo' },
];
const WEEK = DAYS.map((d) => d.code);
const DEFAULT_HOURS = { opens: '09:00', closes: '18:00' };

type Editable = Omit<CompanyProfile, 'slug'>;
type TextField = Exclude<keyof Editable, 'business_hours'>;

@Component({
  selector: 'cleo-profile-form',
  imports: [FormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './profile-form.html',
})
export class ProfileForm {
  private readonly service = inject(TenantSettingsService);
  private readonly tenant = inject(TenantContext);

  protected readonly days = DAYS;
  protected readonly timezones = supportedTimezones();
  protected readonly profile = signal<CompanyProfile | null>(null);
  protected readonly loadError = signal<string | null>(null);
  protected readonly saving = signal(false);
  protected readonly saved = signal(false);
  protected readonly saveError = signal<string | null>(null);

  protected readonly validColor = computed(() => isHexColor(this.profile()?.chat_color ?? ''));
  protected readonly contrast = computed(() => {
    const color = this.profile()?.chat_color ?? '';
    return isHexColor(color) ? contrastWithWhite(color) : 0;
  });
  protected readonly readable = computed(() => this.contrast() >= MIN_CONTRAST);
  /** The preview never paints an invalid value: it falls back to Cléo's blue. */
  protected readonly previewColor = computed(() =>
    this.validColor() ? this.profile()!.chat_color : '#1D4ED8',
  );

  constructor() {
    effect(() => {
      // Reload when the owner picks another company.
      if (this.tenant.tenantId()) void this.load();
    });
  }

  protected set(field: TextField, value: string): void {
    this.profile.update((p) => (p ? { ...p, [field]: value } : p));
    this.saved.set(false);
  }

  protected hoursOf(day: Day): DayHours | undefined {
    return this.profile()?.business_hours.find((h) => h.day === day);
  }

  /** Turning a day on copies the hours of the previous open day, so a week takes few clicks. */
  protected toggleDay(day: Day): void {
    this.profile.update((p) => {
      if (!p) return p;
      if (p.business_hours.some((h) => h.day === day)) {
        return { ...p, business_hours: p.business_hours.filter((h) => h.day !== day) };
      }
      const before = p.business_hours.filter((h) => WEEK.indexOf(h.day) < WEEK.indexOf(day));
      const { opens, closes } = before.at(-1) ?? DEFAULT_HOURS;
      const hours = [...p.business_hours, { day, opens, closes }];
      return {
        ...p,
        business_hours: hours.sort((a, b) => WEEK.indexOf(a.day) - WEEK.indexOf(b.day)),
      };
    });
    this.saved.set(false);
  }

  protected setHours(day: Day, field: 'opens' | 'closes', value: string): void {
    this.profile.update((p) =>
      p
        ? {
            ...p,
            business_hours: p.business_hours.map((h) =>
              h.day === day ? { ...h, [field]: value } : h,
            ),
          }
        : p,
    );
    this.saved.set(false);
  }

  protected async save(): Promise<void> {
    const profile = this.profile();
    if (!profile || this.saving() || !this.readable()) return;
    this.saving.set(true);
    this.saveError.set(null);
    this.saved.set(false);
    try {
      this.profile.set(normalize(await this.service.saveProfile(withoutSlug(profile))));
      this.saved.set(true);
    } catch (error) {
      this.saveError.set(errorMessage(error));
    } finally {
      this.saving.set(false);
    }
  }

  protected async load(): Promise<void> {
    this.loadError.set(null);
    this.profile.set(null);
    try {
      this.profile.set(normalize(await this.service.getProfile()));
    } catch (error) {
      this.loadError.set(errorMessage(error, 'No pudimos cargar el perfil.'));
    }
  }
}

function withoutSlug(profile: CompanyProfile): Editable {
  const editable: Partial<CompanyProfile> = { ...profile };
  delete editable.slug;
  return editable as Editable;
}

/** The API sends times as HH:MM:SS; the time inputs use HH:MM. */
function normalize(profile: CompanyProfile): CompanyProfile {
  return {
    ...profile,
    business_hours: profile.business_hours.map((h) => ({
      ...h,
      opens: h.opens.slice(0, 5),
      closes: h.closes.slice(0, 5),
    })),
  };
}

function supportedTimezones(): string[] {
  try {
    return Intl.supportedValuesOf('timeZone');
  } catch {
    return ['America/Lima'];
  }
}
