import { HttpErrorResponse } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { IntegrationsService } from './integrations.service';
import { UploadPanel } from './upload-panel';

describe('UploadPanel', () => {
  let upload: ReturnType<typeof vi.fn>;

  beforeEach(async () => {
    upload = vi.fn();
    await TestBed.configureTestingModule({
      imports: [UploadPanel],
      providers: [{ provide: IntegrationsService, useValue: { upload } }],
    }).compileComponents();
  });

  async function settle(fixture: ComponentFixture<UploadPanel>) {
    await fixture.whenStable();
    fixture.detectChanges();
    await fixture.whenStable();
  }

  async function pasteAndSubmit(text: string) {
    const fixture = TestBed.createComponent(UploadPanel);
    const element = fixture.nativeElement as HTMLElement;
    await settle(fixture);
    Array.from(element.querySelectorAll<HTMLButtonElement>('[role="tab"]'))
      .find((b) => b.textContent?.includes('Pegar JSON'))!
      .click();
    await settle(fixture);
    const textarea = element.querySelector('textarea')!;
    textarea.value = text;
    textarea.dispatchEvent(new Event('input'));
    await settle(fixture);
    element.querySelector('form')!.dispatchEvent(new Event('submit'));
    await settle(fixture);
    return { fixture, element };
  }

  it('warns about invalid JSON without calling the API', async () => {
    const { element } = await pasteAndSubmit('{"apis": [');

    expect(upload).not.toHaveBeenCalled();
    expect(element.querySelector('[role="alert"]')?.textContent).toContain('El JSON no es válido');
  });

  it('shows the errors of each API when the upload is rejected', async () => {
    upload.mockRejectedValue(
      new HttpErrorResponse({
        status: 422,
        error: {
          detail: 'No se guardó nada: 1 API con errores. Corrígelas y vuelve a subir el archivo.',
          errors: [
            {
              index: 1,
              tool: 'get_debts',
              messages: ['Esta API recibe customer_ref: debe ser PRIVATE.'],
            },
          ],
        },
      }),
    );

    const { element } = await pasteAndSubmit('{"apis": [{}, {}]}');
    const alert = element.querySelector('[role="alert"]')?.textContent ?? '';

    expect(upload).toHaveBeenCalledWith({ apis: [{}, {}] });
    expect(alert).toContain('No se guardó nada');
    expect(alert).toContain('API n.º 2');
    expect(alert).toContain('get_debts');
    expect(alert).toContain('debe ser PRIVATE');
  });

  it('confirms and notifies what was saved', async () => {
    upload.mockResolvedValue({ saved: ['get_debts'] });
    const fixture = TestBed.createComponent(UploadPanel);
    const emitted: string[][] = [];
    fixture.componentInstance.uploaded.subscribe((tools) => emitted.push(tools));
    const element = fixture.nativeElement as HTMLElement;
    await settle(fixture);
    Array.from(element.querySelectorAll<HTMLButtonElement>('[role="tab"]'))[1].click();
    await settle(fixture);
    const textarea = element.querySelector('textarea')!;
    textarea.value = '{"apis": []}';
    textarea.dispatchEvent(new Event('input'));
    await settle(fixture);
    element.querySelector('form')!.dispatchEvent(new Event('submit'));
    await settle(fixture);

    expect(emitted).toEqual([['get_debts']]);
    expect(element.querySelector('[role="status"]')?.textContent).toContain('get_debts');
  });
});
