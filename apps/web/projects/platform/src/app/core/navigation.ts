import type { Role } from './auth.service';
import type { IconName } from '../shared/ui/icon';

export interface NavItem {
  label: string;
  path: string;
  icon: IconName;
  roles: readonly Role[];
}

const ALL: readonly Role[] = ['OWNER', 'ADMIN', 'SUPERVISOR', 'ADVISOR'];

/** Single source for the menu and for the roles each section allows. One entry per section. */
export const NAV_ITEMS: readonly NavItem[] = [
  { label: 'Inicio', path: '/inicio', icon: 'home', roles: ALL },
  {
    label: 'Dashboard',
    path: '/dashboard',
    icon: 'chart',
    roles: ['OWNER', 'ADMIN', 'SUPERVISOR'],
  },
  { label: 'Bandeja', path: '/bandeja', icon: 'inbox', roles: ['ADMIN', 'SUPERVISOR', 'ADVISOR'] },
  { label: 'Mi empresa', path: '/empresa', icon: 'building', roles: ['OWNER', 'ADMIN'] },
  { label: 'Integraciones', path: '/integraciones', icon: 'plug', roles: ['OWNER', 'ADMIN'] },
  { label: 'Usuarios', path: '/usuarios', icon: 'users', roles: ['OWNER', 'ADMIN'] },
  { label: 'Empresas', path: '/empresas', icon: 'briefcase', roles: ['OWNER'] },
];

export function navFor(roles: ReadonlySet<Role>): NavItem[] {
  return NAV_ITEMS.filter((item) => item.roles.some((role) => roles.has(role)));
}
