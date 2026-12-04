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
import { CompanyProfile, Day, TenantSettingsService } from './tenant-settings.service';

export const DAYS: readonly { code: Day; label: string }[] = [
  { code: 'MON', label: 'Lun' },
  { code: 'TUE', label: 'Mar' },
  { code: 'WED', label: 'Mié' },
  { code: 'THU', label: 'Jue' },
  { code: 'FRI', label: 'Vie' },
  { code: 'SAT', label: 'Sáb' },
  { code: 'SUN', label: 'Dom' },
];

type Editable = Omit<CompanyProfile, 'slug'>;
type TextField = Exclude<keyof Editable, 'business_days'>;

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

  protected toggleDay(day: Day): void {
    this.profile.update((p) => {
      if (!p) return p;
      const has = p.business_days.includes(day);
      const days = has ? p.business_days.filter((d) => d !== day) : [...p.business_days, day];
      return { ...p, business_days: DAYS.map((d) => d.code).filter((d) => days.includes(d)) };
    });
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
    opens_at: profile.opens_at.slice(0, 5),
    closes_at: profile.closes_at.slice(0, 5),
  };
}

function supportedTimezones(): string[] {
  try {
    return Intl.supportedValuesOf('timeZone');
  } catch {
    return ['America/Lima'];
  }
}
