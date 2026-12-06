import { Routes } from '@angular/router';
import { authGuard } from './core/auth.guard';

/**
 * /login lives outside the shell; every other screen is a child of it, protected by authGuard
 * with `data: { roles }` taken from NAV_ITEMS. Each section adds one block of child routes.
 */
export const routes: Routes = [
  {
    path: 'login',
    loadComponent: () => import('./features/auth/login/login').then((m) => m.Login),
  },
  {
    path: '',
    loadComponent: () => import('./layouts/shell/shell').then((m) => m.Shell),
    canActivate: [authGuard],
    canActivateChild: [authGuard],
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'inicio' },
      { path: 'inicio', loadComponent: () => import('./features/home/home').then((m) => m.Home) },
      {
        path: 'bandeja',
        data: { roles: ['ADMIN', 'SUPERVISOR', 'ADVISOR'] },
        loadComponent: () => import('./features/advisor-inbox/inbox').then((m) => m.AdvisorInbox),
      },
      {
        path: 'empresa',
        data: { roles: ['OWNER', 'ADMIN'] },
        loadComponent: () =>
          import('./features/tenant-settings/tenant-settings').then((m) => m.TenantSettings),
      },
      {
        path: 'integraciones',
        data: { roles: ['OWNER', 'ADMIN'] },
        loadComponent: () =>
          import('./features/tenant-integrations/tenant-integrations').then(
            (m) => m.TenantIntegrations,
          ),
      },
      {
        path: 'dashboard',
        data: { roles: ['OWNER', 'ADMIN', 'SUPERVISOR'] },
        loadComponent: () =>
          import('./features/tenant-dashboard/dashboard').then((m) => m.TenantDashboard),
      },
      {
        path: 'usuarios',
        data: { roles: ['OWNER', 'ADMIN'] },
        loadComponent: () =>
          import('./features/platform-admin/users/users-page').then((m) => m.UsersPage),
      },
      {
        path: 'empresas',
        data: { roles: ['OWNER'] },
        loadComponent: () =>
          import('./features/platform-admin/companies/companies-page').then((m) => m.CompaniesPage),
      },
    ],
  },
  { path: '**', redirectTo: '' },
];
