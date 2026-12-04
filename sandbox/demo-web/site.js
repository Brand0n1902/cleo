// Cobranzas Demo (fictitious): simulated login and installation of Cléo's chat widget.
// It imports nothing from Cléo's apps: it uses the widget exactly as a real company would.
(function () {
  'use strict';

  var DEMO_API = 'http://localhost:8100'; // the company's backend (sandbox/demo-api)
  var CLEO_LOADER = 'http://localhost:8080/widget/loader.js'; // served by Cléo's "web" container
  var SESSION_KEY = 'cobranzas-demo:customer';

  function currentCustomer() {
    try {
      return sessionStorage.getItem(SESSION_KEY);
    } catch (e) {
      return null;
    }
  }

  function saveCustomer(customerRef) {
    try {
      if (customerRef) {
        sessionStorage.setItem(SESSION_KEY, customerRef);
      } else {
        sessionStorage.removeItem(SESSION_KEY);
      }
    } catch (e) {
      // The demo still works for this page view.
    }
  }

  // 1. Session for Cléo: the widget calls this to get a short-lived identity token.
  //    A real company signs it in its backend for the customer of ITS session cookie.
  window.cleoGetToken = function () {
    var customerRef = currentCustomer();
    if (!customerRef) {
      return Promise.resolve(null);
    }
    return fetch(DEMO_API + '/cleo/token', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ customer_ref: customerRef }),
    })
      .then(function (response) {
        return response.ok ? response.json() : null;
      })
      .then(function (body) {
        return body ? body.token : null;
      });
  };

  // 2. The widget: the same <script> a company pastes in its site.
  var loader = document.createElement('script');
  loader.src = CLEO_LOADER;
  loader.async = true;
  loader.setAttribute('data-tenant', 'cobranzas-demo');
  document.body.appendChild(loader);

  // 3. Simulated login.
  var form = document.getElementById('login-form');
  var select = document.getElementById('customer');
  var loginError = document.getElementById('login-error');
  var welcome = document.getElementById('welcome');
  var welcomeTitle = document.getElementById('welcome-title');
  var session = document.getElementById('session');

  function render() {
    var customerRef = currentCustomer();
    var option = customerRef && select.querySelector('option[value="' + customerRef + '"]');
    var name = option ? option.textContent.trim().split(' · ')[0] : '';
    form.hidden = Boolean(customerRef);
    welcome.hidden = !customerRef;
    welcomeTitle.textContent = 'Hola, ' + name;
    session.textContent = customerRef ? 'Sesión iniciada: ' + name : 'Sin sesión';
  }

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    loginError.hidden = true;
    var customerRef = select.value;
    // Checks that the backend knows the customer before "logging in".
    saveCustomer(customerRef);
    window
      .cleoGetToken()
      .then(function (token) {
        if (!token) {
          throw new Error('no token');
        }
        render();
      })
      .catch(function () {
        saveCustomer(null);
        loginError.textContent =
          'No pudimos iniciar sesión. Revisa que la API de la empresa esté levantada (puerto 8100).';
        loginError.hidden = false;
      });
  });

  document.getElementById('logout').addEventListener('click', function () {
    saveCustomer(null);
    // The widget forgets the conversation: key on shared computers.
    if (window.Cleo && window.Cleo.reset) {
      window.Cleo.reset();
    }
    render();
  });

  render();
})();
