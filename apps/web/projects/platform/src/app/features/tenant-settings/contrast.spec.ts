import { contrastWithWhite, isHexColor, MIN_CONTRAST } from './contrast';

describe('contrastWithWhite', () => {
  it('matches the design system values', () => {
    expect(contrastWithWhite('#1D4ED8')).toBeCloseTo(6.7, 1);
    expect(contrastWithWhite('#38BDF8')).toBeLessThan(MIN_CONTRAST);
    expect(contrastWithWhite('#000000')).toBeCloseTo(21, 5);
  });

  it('recognizes only #RRGGBB colors', () => {
    expect(isHexColor('#1d4ed8')).toBe(true);
    expect(isHexColor('#123')).toBe(false);
    expect(isHexColor('azul')).toBe(false);
  });
});
