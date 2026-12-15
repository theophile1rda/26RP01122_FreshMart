import { describe, it, expect } from 'vitest';
import { calculateCartSummary, formatPaymentLabel, formatRWF, hasPermission } from '../utils';

describe('FreshMart frontend helpers', () => {
  it('formats RWF currency cleanly', () => {
    expect(formatRWF(14500)).toBe('14,500 RWF');
  });

  it('computes shopping list total cleanly', () => {
    const summary = calculateCartSummary([
      { unit_price: 9500, quantity: 2 },
      { unit_price: 1800, quantity: 3 },
    ]);
    expect(summary.subtotal).toBe(24400);
    expect(summary.total).toBe(24400);
  });

  it('formats payment labels and checks role permissions', () => {
    expect(formatPaymentLabel('MOMO')).toBe('Mobile Money');
    expect(hasPermission({ role: 'CASHIER', permissions: ['pos:sell'] }, 'pos:sell')).toBe(true);
    expect(hasPermission({ role: 'CASHIER', permissions: ['pos:sell'] }, 'users:manage')).toBe(false);
    expect(hasPermission({ role: 'ADMIN', permissions: [] }, 'users:manage')).toBe(true);
  });
});
