import { describe, expect, it } from 'vitest';
import { DisplayLabelPipe } from './display-label.pipe';
import { formatMoney, formatNumber } from './format-number';

describe('display formatting', () => {
  it('formats whole amounts and preserves meaningful cents', () => {
    expect(formatMoney('6500000.00', 'MXN')).toBe('$6,500,000 MXN');
    expect(formatMoney('1250.50', 'USD')).toBe('$1,250.50 USD');
    expect(formatMoney(null)).toBe('—');
    expect(formatNumber('1200.50')).toBe('1,200.5');
  });

  it('shows readable labels without exposing internal codes', () => {
    const pipe = new DisplayLabelPipe();
    expect(pipe.transform('captacion')).toBe('Captación');
    expect(pipe.transform('no_asistio')).toBe('No asistió');
    expect(pipe.transform('departamento')).toBe('Departamento');
    expect(pipe.transform('cliente_activo')).toBe('Cliente activo');
  });
});
