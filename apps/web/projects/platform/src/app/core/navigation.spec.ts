import { NAV_ITEMS, navFor } from './navigation';
import type { Role } from './auth.service';

describe('navFor', () => {
  it('shows only the sections a role may use', () => {
    const advisor = navFor(new Set<Role>(['ADVISOR'])).map((item) => item.path);

    for (const item of NAV_ITEMS) {
      expect(advisor.includes(item.path)).toBe(item.roles.includes('ADVISOR'));
    }
    expect(advisor).not.toContain('/integraciones');
    expect(advisor).not.toContain('/usuarios');
    expect(advisor).not.toContain('/empresas');
  });

  it('shows home to everyone', () => {
    expect(navFor(new Set<Role>(['SUPERVISOR'])).map((item) => item.path)).toContain('/inicio');
  });
});
