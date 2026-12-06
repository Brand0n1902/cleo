import { createCustomElement } from '@angular/elements';
import { createApplication } from '@angular/platform-browser';
import { appConfig } from './app/app.config';
import { ChatWidget } from './app/chat-widget';

// Defines <cleo-chat>; loader.js inserts the element and loads this bundle.
if (!customElements.get('cleo-chat')) {
  createApplication(appConfig)
    .then((app) => {
      customElements.define(
        'cleo-chat',
        createCustomElement(ChatWidget, { injector: app.injector }),
      );
    })
    .catch((err) => console.error('Cléo:', err));
}
