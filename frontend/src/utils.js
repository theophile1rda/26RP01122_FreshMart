export function formatRWF(amount) {
  const numeric = Number(amount || 0);
  return `${Math.round(numeric).toLocaleString('en-US')} RWF`;
}

export function calculateCartSummary(cartItems, redeemPoints = 0, pointValueRwf = 50) {
  const subtotal = cartItems.reduce(
    (sum, item) => sum + Number(item.unit_price) * Number(item.quantity),
    0
  );
  const maxDiscount = Math.max(0, Number(redeemPoints || 0)) * pointValueRwf;
  const discount = Math.min(subtotal, maxDiscount);
  const total = Math.max(0, subtotal - discount);
  return { subtotal, discount, total };
}

export function hasPermission(user, perm) {
  if (!user) return false;
  if (user.role === 'ADMIN') return true;
  return Array.isArray(user.permissions) && user.permissions.includes(perm);
}

export function formatPaymentLabel(method) {
  switch (method) {
    case 'MOMO':
      return 'Mobile Money';
    case 'CARD':
      return 'Card';
    default:
      return 'Cash';
  }
}

export function getTierBadgeClass(tier) {
  switch (tier) {
    case 'GOLD':
      return 'badge badge-gold';
    case 'SILVER':
      return 'badge badge-silver';
    default:
      return 'badge badge-bronze';
  }
}
