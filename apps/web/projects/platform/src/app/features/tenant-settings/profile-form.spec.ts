import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { TenantContext } from '../../core/tenant-context';
import { ProfileForm } from './profile-form';
import { CompanyProfile, TenantSettingsService } from './tenant-settings.service';

const PROFILE: CompanyProfile = {
  slug: 'cobranzas-demo',
  name: 'Cobranzas Demo',
  description: '',
  assistant_name: 'Cléo',
  chat_color: '#1D4ED8',
  timezone: 'America/Lima',
  business_days: ['MON', 'TUE'],
  opens_at: '09:00:00',
  closes_at: '18:30:00',
  phone: '',
  whatsapp: '',
  email: '',
  judicial_contact: '',
};

describe('ProfileForm', () => {
  let saveProfile: ReturnType<typeof vi.fn>;

  beforeEach(async () => {
    saveProfile = vi.fn().mockImplementation(async (p) => ({ ...PROFILE, ...p }));
    await TestBed.configureTestingModule({
      imports: [ProfileForm],
      providers: [
        { provide: TenantContext, useValue: { tenantId: signal('t1') } },
        {
          provide: TenantSettingsService,
          useValue: { getProfile: vi.fn().mockResolvedValue(PROFILE), saveProfile },
        },
      ],
    }).compileComponents();
  });

  async function render() {
    const fixture = TestBed.createComponent(ProfileForm);
    await fixture.whenStable();
    fixture.detectChanges();
    return { fixture, element: fixture.nativeElement as HTMLElement };
  }

  async function typeColor(
    element: HTMLElement,
    fixture: { whenStable(): Promise<unknown> },
    value: string,
  ) {
    const input = element.querySelector<HTMLInputElement>('input[name="chat_color"]')!;
    input.value = value;
    input.dispatchEvent(new Event('input'));
    await fixture.whenStable();
  }

  it('paints the customer bubble with the chosen color', async () => {
    const { fixture, element } = await render();

    await typeColor(element, fixture, '#1E40AF');

    const bubble = element.querySelector<HTMLElement>('[data-testid="customer-bubble"]')!;
    expect(bubble.style.backgroundColor).toBe('rgb(30, 64, 175)');
    expect(element.querySelector('[data-testid="contrast-warning"]')).toBeNull();
  });

  it('warns and blocks saving when white text would not be readable', async () => {
    const { fixture, element } = await render();

    await typeColor(element, fixture, '#38BDF8');

    expect(element.querySelector('[data-testid="contrast-warning"]')?.textContent).toContain(
      'no se leería bien',
    );
    const submit = element.querySelector<HTMLButtonElement>('button[type="submit"]')!;
    expect(submit.disabled).toBe(true);
  });

  it('saves the profile without the slug and confirms it', async () => {
    const { fixture, element } = await render();

    element.querySelector('form')!.dispatchEvent(new Event('submit'));
    await fixture.whenStable();

    const sent = saveProfile.mock.calls[0][0];
    expect(sent.slug).toBeUndefined();
    expect(sent.opens_at).toBe('09:00');
    expect(element.querySelector('[role="status"]')?.textContent).toContain('Cambios guardados');
  });
});
