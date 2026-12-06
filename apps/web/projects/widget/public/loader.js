/*
 * Cléo widget loader: the only script a company pastes in its site (docs/arquitectura/widget.md).
 *   <script src="https://<cleo>/widget/loader.js" data-tenant="<slug>" async></script>
 * Optional: data-api-base="https://<cleo-api>" (default: the origin of this script).
 */
(function () {
  'use strict';
  var script = document.currentScript;
  var cleo = (window.Cleo = window.Cleo || {});
  if (!script || cleo.loaded) {
    return;
  }
  var tenant = script.getAttribute('data-tenant');
  if (!tenant) {
    console.error('Cléo: falta el atributo data-tenant en el script del widget.');
    return;
  }
  cleo.loaded = true;

  var base = new URL('.', script.src).href;
  var apiBase = script.getAttribute('data-api-base') || new URL(script.src).origin;

  // The company site calls Cleo.reset() when the visitor logs out: the widget forgets the chat.
  cleo.reset = function () {
    window.dispatchEvent(new Event('cleo:reset'));
  };

  function install() {
    // @font-face does not work inside a shadow root, so the widget's font is declared here.
    var font = document.createElement('style');
    font.textContent =
      "@font-face{font-family:'Inter';src:url('" +
      base +
      "fonts/Inter-Variable.ttf') format('truetype');font-weight:100 900;font-display:swap}";
    document.head.appendChild(font);

    var chat = document.createElement('cleo-chat');
    chat.setAttribute('tenant', tenant);
    chat.setAttribute('api-base', apiBase);
    document.body.appendChild(chat);

    var bundle = document.createElement('script');
    bundle.type = 'module';
    bundle.src = base + 'main.js';
    document.head.appendChild(bundle);
  }

  // After the page has loaded: the widget never slows down the company's site.
  if (document.readyState === 'complete') {
    install();
  } else {
    window.addEventListener('load', install);
  }
})();
