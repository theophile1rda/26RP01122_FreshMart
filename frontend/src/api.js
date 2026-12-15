const API_BASE = '';
const TOKEN_KEY = 'freshmart_access_token';

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY) || '';
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request(path, options = {}) {
  const token = getStoredToken();
  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch {
      // ignore non-JSON body
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  health: () => request('/health'),
  login: (payload) => request('/api/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
  me: () => request('/api/auth/me'),
  getBranches: () => request('/api/branches'),

  // Admin: users, permissions, activity
  getPermissions: () => request('/api/admin/permissions'),
  getUsers: () => request('/api/admin/users'),
  createUser: (payload) => request('/api/admin/users', { method: 'POST', body: JSON.stringify(payload) }),
  updateUser: (userId, payload) =>
    request(`/api/admin/users/${userId}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  getActivityLogs: () => request('/api/admin/activity'),

  // Catalog & prices
  getCategories: () => request('/api/categories'),
  createCategory: (payload) => request('/api/categories', { method: 'POST', body: JSON.stringify(payload) }),
  getProducts: () => request('/api/products'),
  createProduct: (payload) => request('/api/products', { method: 'POST', body: JSON.stringify(payload) }),
  updateProductPrice: (productId, payload) =>
    request(`/api/products/${productId}/price`, { method: 'PATCH', body: JSON.stringify(payload) }),

  // Inventory & losses
  getInventory: (branchId, lowStockOnly = false) => {
    const params = new URLSearchParams();
    if (branchId) params.set('branch_id', branchId);
    if (lowStockOnly) params.set('low_stock_only', 'true');
    return request(`/api/inventory?${params.toString()}`);
  },
  receiveStockDirect: (payload) =>
    request('/api/inventory/receive', { method: 'POST', body: JSON.stringify(payload) }),
  getStockLosses: (branchId) =>
    request(`/api/inventory/losses${branchId ? `?branch_id=${branchId}` : ''}`),
  recordStockLoss: (payload) =>
    request('/api/inventory/losses', { method: 'POST', body: JSON.stringify(payload) }),

  // Suppliers
  getSuppliers: () => request('/api/suppliers'),
  getSupplierOrders: (branchId) =>
    request(`/api/supplier-orders${branchId ? `?branch_id=${branchId}` : ''}`),
  createSupplierOrder: (payload) =>
    request('/api/supplier-orders', { method: 'POST', body: JSON.stringify(payload) }),
  receiveSupplierOrder: (orderId) =>
    request(`/api/supplier-orders/${orderId}/receive`, { method: 'POST' }),

  // POS Sales (confidential, no customer PII)
  getSales: (branchId) => request(`/api/sales${branchId ? `?branch_id=${branchId}` : ''}`),
  createSale: (payload) => request('/api/sales', { method: 'POST', body: JSON.stringify(payload) }),

  // Reports
  getDailyReport: () => request('/api/reports/daily-sales'),
  getTodayReport: () => request('/api/reports/today'),
  getInventoryReport: (branchId) =>
    request(`/api/reports/inventory${branchId ? `?branch_id=${branchId}` : ''}`),
};
