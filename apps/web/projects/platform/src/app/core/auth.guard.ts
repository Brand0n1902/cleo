import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { AuthService, Role } from './auth.service';

/** Without a session, go to the login and come back afterwards; without the role, go home. */
export const authGuard: CanActivateFn = async (route, state) => {
  const auth = inject(AuthService);
  const router = inject(Router);
  const me = await auth.loadMe();
  if (!me) {
    return router.createUrlTree(['/login'], { queryParams: { volver: state.url } });
  }
  const roles = route.data['roles'] as readonly Role[] | undefined;
  if (roles && !auth.hasAnyRole(roles)) {
    return router.createUrlTree(['/inicio']);
  }
  return true;
};
