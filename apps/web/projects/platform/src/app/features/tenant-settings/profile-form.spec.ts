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
  business_hours: ['MON', 'TUE', 'WED', 'THU', 'FRI'].map((day) => ({
    day: day as CompanyProfile['business_hours'][number]['day'],
    opens: '09:00:00',
    closes: '18:30:00',
  })),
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
    expect(sent.business_hours[0]).toEqual({ day: 'MON', opens: '09:00', closes: '18:30' });
    expect(element.querySelector('[role="status"]')?.textContent).toContain('Cambios guardados');
  });

  it('turning Saturday on copies Friday and saves its own closing time', async () => {
    const { fixture, element } = await render();
    const saturday = () => element.querySelector<HTMLElement>('[data-testid="day-SAT"]')!;

    saturday().querySelector('button')!.click();
    await fixture.whenStable();
    fixture.detectChanges(); // renders Saturday's inputs
    await fixture.whenStable(); // ngModel writes their values one tick later
    const [, closes] = saturday().querySelectorAll<HTMLInputElement>('input[type="time"]');
    expect(closes.value).toBe('18:30');
    closes.value = '13:00';
    closes.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    element.querySelector('form')!.dispatchEvent(new Event('submit'));
    await fixture.whenStable();

    const sent = saveProfile.mock.calls[0][0];
    expect(sent.business_hours.map((h: { day: string }) => h.day)).toEqual([
      'MON',
      'TUE',
      'WED',
      'THU',
      'FRI',
      'SAT',
    ]);
    expect(sent.business_hours[5]).toEqual({ day: 'SAT', opens: '09:00', closes: '13:00' });
  });

  it('a day without service says so', async () => {
    const { element } = await render();

    expect(element.querySelector('[data-testid="day-SUN"]')?.textContent).toContain('Sin atención');
  });
});
