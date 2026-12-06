import { provideHttpClient, withFetch } from '@angular/common/http';
import { ApplicationConfig } from '@angular/core';

// No global error listeners: the widget runs inside the company's page and must not catch its errors.
export const appConfig: ApplicationConfig = {
  providers: [provideHttpClient(withFetch())],
};
