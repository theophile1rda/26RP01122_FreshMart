import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { api, getStoredToken, setStoredToken } from './api';
import { calculateCartSummary, formatPaymentLabel, formatRWF, hasPermission } from './utils';

const NAV_ICONS = {
  pos: (
    <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="2">
      <rect x="2" y="4" width="20" height="14" rx="2" />
      <path d="M6 20h12M8 10h8M8 14h4" />
    </svg>
  ),
  'today-report': (
    <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M6 9V2h12v7" />
      <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" />
      <rect x="6" y="14" width="12" height="8" />
    </svg>
  ),
  inventory: (
    <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z" />
      <path d="M3.27 6.96 12 12.01l8.73-5.05M12 22.08V12" />
    </svg>
  ),
  'inv-report': (
    <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
      <path d="M14 2v6h6M8 13h8M8 17h5" />
    </svg>
  ),
  catalog: (
    <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M20.59 13.41 13.42 20.58a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z" />
      <circle cx="7" cy="7" r="1.5" />
    </svg>
  ),
  'sales-report': (
    <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M3 3v18h18" />
      <path d="m19 9-5 5-4-4-3 3" />
    </svg>
  ),
  'admin-users': (
    <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
      <circle cx="9" cy="7" r="4" />
      <path d="M23 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75" />
    </svg>
  ),
};

export default function App() {
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [loginForm, setLoginForm] = useState({ username: '', password: '' });
  const [activeTab, setActiveTab] = useState('');
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [banner, setBanner] = useState(null);
  const [health, setHealth] = useState(null);

  const [branches, setBranches] = useState([]);
  const [selectedBranchId, setSelectedBranchId] = useState('');
  const [categories, setCategories] = useState([]);
  const [products, setProducts] = useState([]);
  const [inventory, setInventory] = useState([]);
  const [suppliers, setSuppliers] = useState([]);
  const [orders, setOrders] = useState([]);
  const [losses, setLosses] = useState([]);
  const [sales, setSales] = useState([]);
  const [dailyReport, setDailyReport] = useState(null);
  const [todayReport, setTodayReport] = useState(null);
  const [inventoryReport, setInventoryReport] = useState(null);
  const [users, setUsers] = useState([]);
  const [allPermissions, setAllPermissions] = useState([]);
  const [activityLogs, setActivityLogs] = useState([]);

  // Cashier POS state (confidential: no customer info)
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedPosProductId, setSelectedPosProductId] = useState('');
  const [posQuantity, setPosQuantity] = useState(1);
  const [cart, setCart] = useState([]);
  const [paymentMethod, setPaymentMethod] = useState('MOMO');
  const [lastConfirmedSale, setLastConfirmedSale] = useState(null);
  const [activeReceipt, setActiveReceipt] = useState(null);

  // Inventory Manager forms
  const [receiptForm, setReceiptForm] = useState({
    supplier_id: '',
    product_id: '',
    quantity: 20,
    unit_cost: '',
  });
  const [lossForm, setLossForm] = useState({
    product_id: '',
    quantity: 1,
    loss_type: 'DAMAGED',
    reason: '',
  });
  const [showLowStockOnly, setShowLowStockOnly] = useState(false);
  const [lossTypeFilter, setLossTypeFilter] = useState('ALL');

  // Admin forms
  const [newUserForm, setNewUserForm] = useState({
    username: '',
    full_name: '',
    password: '',
    role: 'CASHIER',
    branch_id: '',
  });
  const [newCategoryForm, setNewCategoryForm] = useState({ name: '', description: '' });
  const [newProductForm, setNewProductForm] = useState({
    sku: '',
    name: '',
    category: 'Food',
    unit_price: '',
    reorder_level: 15,
    initial_stock: 30,
  });
  const [priceEdits, setPriceEdits] = useState({});
  const [editingUser, setEditingUser] = useState(null);

  const notify = (type, text) => setBanner({ type, text });

  const navSections = useMemo(() => {
    if (!user) return [];
    if (user.role === 'CASHIER') {
      return [
        {
          title: 'MENU',
          items: [{ id: 'pos', label: 'POS Checkout' }],
        },
      ];
    }
    const sections = [
      {
        title: 'OPERATIONS',
        items: [
          hasPermission(user, 'pos:sell') && { id: 'pos', label: 'POS Checkout' },
        ].filter(Boolean),
      },
      {
        title: 'INVENTORY & SUPPLY',
        items: [
          hasPermission(user, 'inventory:view') && { id: 'inventory', label: 'Stock & Suppliers' },
          hasPermission(user, 'reports:inventory') && { id: 'inv-report', label: 'Inventory & Spoilage' },
        ].filter(Boolean),
      },
      {
        title: 'ADMINISTRATION',
        items: [
          (hasPermission(user, 'catalog:manage') || hasPermission(user, 'prices:manage')) && {
            id: 'catalog',
            label: 'Categories & Pricing',
          },
          hasPermission(user, 'reports:sales') && { id: 'sales-report', label: 'Sales Reports' },
          (hasPermission(user, 'users:manage') || hasPermission(user, 'activity:view')) && {
            id: 'admin-users',
            label: 'Staff & Activity',
          },
        ].filter(Boolean),
      },
    ];
    return sections.filter((section) => section.items.length > 0);
  }, [user]);

  const availableTabs = useMemo(
    () => navSections.flatMap((section) => section.items),
    [navSections]
  );

  const activeNavItem = useMemo(
    () => availableTabs.find((tab) => tab.id === activeTab) || availableTabs[0] || null,
    [availableTabs, activeTab]
  );

  useEffect(() => {
    if (availableTabs.length > 0 && !availableTabs.some((t) => t.id === activeTab)) {
      setActiveTab(availableTabs[0].id);
    }
  }, [availableTabs, activeTab]);

  const loadWorkspaceData = useCallback(async (currentUser, branchId) => {
    if (!currentUser) return;
    try {
      const [h, b, cats, prods] = await Promise.all([
        api.health(),
        api.getBranches(),
        api.getCategories(),
        api.getProducts(),
      ]);
      setHealth(h);
      setBranches(b);
      setCategories(cats);
      setProducts(prods);

      const effectiveBranch =
        branchId || (currentUser.branch_id ? String(currentUser.branch_id) : b[0] ? String(b[0].id) : '');
      if (!branchId && effectiveBranch) {
        setSelectedBranchId(effectiveBranch);
      }

      const tasks = [];
      if (hasPermission(currentUser, 'inventory:view') || hasPermission(currentUser, 'pos:sell')) {
        tasks.push(api.getInventory(effectiveBranch || undefined).then(setInventory));
      }
      if (hasPermission(currentUser, 'inventory:view')) {
        tasks.push(
          api.getSuppliers().then(setSuppliers),
          api.getSupplierOrders(effectiveBranch || undefined).then(setOrders),
          api.getStockLosses(effectiveBranch || undefined).then(setLosses)
        );
      }
      if (hasPermission(currentUser, 'pos:sell')) {
        tasks.push(
          api.getSales(effectiveBranch || undefined).then(setSales),
          api.getTodayReport().then(setTodayReport)
        );
      }
      if (hasPermission(currentUser, 'reports:sales')) {
        tasks.push(api.getDailyReport().then(setDailyReport));
      }
      if (hasPermission(currentUser, 'reports:inventory')) {
        tasks.push(api.getInventoryReport(effectiveBranch || undefined).then(setInventoryReport));
      }
      if (hasPermission(currentUser, 'users:manage')) {
        tasks.push(api.getUsers().then(setUsers), api.getPermissions().then(setAllPermissions));
      }
      if (hasPermission(currentUser, 'activity:view')) {
        tasks.push(api.getActivityLogs().then(setActivityLogs));
      }
      await Promise.all(tasks);
    } catch (err) {
      notify('error', err.message);
    }
  }, []);

  useEffect(() => {
    const bootstrap = async () => {
      const token = getStoredToken();
      if (!token) {
        setAuthLoading(false);
        return;
      }
      try {
        const me = await api.me();
        setUser(me);
        await loadWorkspaceData(me, '');
      } catch {
        setStoredToken('');
        setUser(null);
      } finally {
        setAuthLoading(false);
      }
    };
    bootstrap();
  }, [loadWorkspaceData]);

  useEffect(() => {
    if (user && selectedBranchId) {
      loadWorkspaceData(user, selectedBranchId);
    }
  }, [user, selectedBranchId, loadWorkspaceData]);

  const handleLogin = async (e) => {
    e.preventDefault();
    try {
      const res = await api.login(loginForm);
      setStoredToken(res.access_token);
      setUser(res.user);
      setBanner(null);
      setLoginForm({ username: '', password: '' });
      const initBranch = res.user.branch_id ? String(res.user.branch_id) : '';
      setSelectedBranchId(initBranch);
      await loadWorkspaceData(res.user, initBranch);
    } catch (err) {
      notify('error', err.message);
    }
  };

  const handleLogout = () => {
    setStoredToken('');
    setUser(null);
    setCart([]);
    setLastConfirmedSale(null);
    setActiveReceipt(null);
    setActiveTab('');
    setBanner(null);
  };

  const branchInventory = useMemo(() => {
    return inventory.filter((item) => {
      if (selectedBranchId && String(item.branch_id) !== String(selectedBranchId)) return false;
      if (showLowStockOnly && !item.low_stock) return false;
      return true;
    });
  }, [inventory, selectedBranchId, showLowStockOnly]);

  const lowStockCount = useMemo(
    () =>
      inventory.filter(
        (item) =>
          (!selectedBranchId || String(item.branch_id) === String(selectedBranchId)) &&
          item.low_stock
      ).length,
    [inventory, selectedBranchId]
  );

  const filteredPosCatalog = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return inventory.filter((item) => {
      if (selectedBranchId && String(item.branch_id) !== String(selectedBranchId)) return false;
      if (q && !item.name.toLowerCase().includes(q) && !item.sku.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [inventory, selectedBranchId, searchQuery]);

  const cartSummary = useMemo(() => calculateCartSummary(cart, 0), [cart]);

  const addProductToCart = (item, qtyToAdd = 1) => {
    const qty = Math.max(1, Number(qtyToAdd || 1));
    setCart((prev) => {
      const existing = prev.find((c) => c.product_id === item.product_id);
      if (existing) {
        const nextQty = Math.min(existing.quantity + qty, item.quantity);
        return prev.map((c) =>
          c.product_id === item.product_id ? { ...c, quantity: nextQty } : c
        );
      }
      if (item.quantity <= 0) return prev;
      return [
        ...prev,
        {
          product_id: item.product_id,
          name: item.name,
          unit_price: item.unit_price,
          quantity: Math.min(qty, item.quantity),
          maxStock: item.quantity,
        },
      ];
    });
  };

  const handleAddFromDropdown = (e) => {
    e.preventDefault();
    const item = filteredPosCatalog.find(
      (p) => String(p.product_id) === String(selectedPosProductId)
    );
    if (!item || item.quantity <= 0) return;
    addProductToCart(item, posQuantity);
    setSelectedPosProductId('');
    setPosQuantity(1);
  };

  const updateCartQty = (productId, delta) => {
    setCart((prev) =>
      prev
        .map((c) => {
          if (c.product_id !== productId) return c;
          const next = c.quantity + delta;
          if (next <= 0) return null;
          return { ...c, quantity: Math.min(next, c.maxStock) };
        })
        .filter(Boolean)
    );
  };

  const removeFromCart = (productId) => {
    setCart((prev) => prev.filter((c) => c.product_id !== productId));
  };

  const handleCheckout = async (e) => {
    e.preventDefault();
    if (!selectedBranchId || cart.length === 0) return;
    try {
      const sale = await api.createSale({
        branch_id: Number(selectedBranchId),
        payment_method: paymentMethod,
        items: cart.map((c) => ({ product_id: c.product_id, quantity: c.quantity })),
      });
      setCart([]);
      setLastConfirmedSale(sale);
      setActiveReceipt(sale);
      notify(
        'success',
        `Payment confirmed (${formatPaymentLabel(sale.payment_method)}). Receipt ${sale.receipt_number} generated.`
      );
      await loadWorkspaceData(user, selectedBranchId);
    } catch (err) {
      notify('error', err.message);
    }
  };

  const handleReprintReceipt = (sale) => {
    setActiveReceipt(sale);
    window.setTimeout(() => {
      window.print();
    }, 150);
  };

  const handleDirectReceipt = async (e) => {
    e.preventDefault();
    try {
      const res = await api.receiveStockDirect({
        branch_id: Number(selectedBranchId),
        supplier_id: Number(receiptForm.supplier_id),
        product_id: Number(receiptForm.product_id),
        quantity: Number(receiptForm.quantity),
        unit_cost: Number(receiptForm.unit_cost),
      });
      setReceiptForm({ supplier_id: '', product_id: '', quantity: 20, unit_cost: '' });
      notify('success', `Recorded delivery ${res.order_number} (+${res.quantity} units added to stock)`);
      await loadWorkspaceData(user, selectedBranchId);
    } catch (err) {
      notify('error', err.message);
    }
  };

  const handleReceivePO = async (orderId) => {
    try {
      const res = await api.receiveSupplierOrder(orderId);
      notify('success', `PO ${res.order_number} received (+${res.quantity} units added to stock)`);
      await loadWorkspaceData(user, selectedBranchId);
    } catch (err) {
      notify('error', err.message);
    }
  };

  const handleRecordLoss = async (e) => {
    e.preventDefault();
    try {
      const res = await api.recordStockLoss({
        branch_id: Number(selectedBranchId),
        product_id: Number(lossForm.product_id),
        quantity: Number(lossForm.quantity),
        loss_type: lossForm.loss_type,
        reason: lossForm.reason,
      });
      setLossForm({ product_id: '', quantity: 1, loss_type: 'DAMAGED', reason: '' });
      notify(
        'success',
        `${res.reference_number}: Deducted ${res.quantity}x ${res.product_name} (${res.loss_type}) from stock.`
      );
      await loadWorkspaceData(user, selectedBranchId);
    } catch (err) {
      notify('error', err.message);
    }
  };

  const handleCreateCategory = async (e) => {
    e.preventDefault();
    try {
      const cat = await api.createCategory(newCategoryForm);
      setNewCategoryForm({ name: '', description: '' });
      notify('success', `Category '${cat.name}' created`);
      await loadWorkspaceData(user, selectedBranchId);
    } catch (err) {
      notify('error', err.message);
    }
  };

  const handleCreateProduct = async (e) => {
    e.preventDefault();
    try {
      const prod = await api.createProduct({
        ...newProductForm,
        unit_price: Number(newProductForm.unit_price),
        reorder_level: Number(newProductForm.reorder_level),
        initial_stock: Number(newProductForm.initial_stock),
      });
      setNewProductForm({
        sku: '',
        name: '',
        category: categories[0]?.name || 'Food',
        unit_price: '',
        reorder_level: 15,
        initial_stock: 30,
      });
      notify('success', `Added '${prod.name}' (${formatRWF(prod.unit_price)}) across all branches`);
      await loadWorkspaceData(user, selectedBranchId);
    } catch (err) {
      notify('error', err.message);
    }
  };

  const handleSavePrice = async (prod) => {
    const newPrice = Number(priceEdits[prod.id] ?? prod.unit_price);
    try {
      await api.updateProductPrice(prod.id, { unit_price: newPrice });
      notify('success', `Updated price for ${prod.name} to ${formatRWF(newPrice)}`);
      await loadWorkspaceData(user, selectedBranchId);
    } catch (err) {
      notify('error', err.message);
    }
  };

  const handleRegisterUser = async (e) => {
    e.preventDefault();
    try {
      const created = await api.createUser({
        ...newUserForm,
        branch_id: newUserForm.branch_id ? Number(newUserForm.branch_id) : Number(selectedBranchId || 1),
      });
      setNewUserForm({
        username: '',
        full_name: '',
        password: '',
        role: 'CASHIER',
        branch_id: '',
      });
      notify('success', `Registered ${created.role} account '${created.username}'`);
      await loadWorkspaceData(user, selectedBranchId);
    } catch (err) {
      notify('error', err.message);
    }
  };

  const handleToggleUserActive = async (target) => {
    try {
      await api.updateUser(target.id, { is_active: !target.is_active });
      notify('success', `${target.username} is now ${!target.is_active ? 'active' : 'disabled'}`);
      await loadWorkspaceData(user, selectedBranchId);
    } catch (err) {
      notify('error', err.message);
    }
  };

  const handleSavePermissions = async () => {
    if (!editingUser) return;
    try {
      await api.updateUser(editingUser.id, {
        role: editingUser.role,
        permissions: editingUser.permissions,
      });
      setEditingUser(null);
      notify('success', `Updated permissions for ${editingUser.username}`);
      await loadWorkspaceData(user, selectedBranchId);
    } catch (err) {
      notify('error', err.message);
    }
  };

  const toggleEditingPermission = (perm) => {
    if (!editingUser) return;
    const exists = editingUser.permissions.includes(perm);
    setEditingUser({
      ...editingUser,
      permissions: exists
        ? editingUser.permissions.filter((p) => p !== perm)
        : [...editingUser.permissions, perm],
    });
  };

  if (authLoading) {
    return (
      <div className="login-shell">
        <div className="login-card">Loading FreshMart POS...</div>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="login-shell">
        <div className="login-card">
          <div className="login-brand">
            <span className="brand-mark">FM</span>
            <div>
              <h1>FreshMart Kigali</h1>
              <p className="subtitle">Supermarket POS, Inventory & Management System</p>
            </div>
          </div>

          {banner && (
            <div className={`banner ${banner.type}`}>
              <span>{banner.text}</span>
              <button onClick={() => setBanner(null)}>×</button>
            </div>
          )}

          <form onSubmit={handleLogin} className="stack">
            <label>
              Username
              <input
                value={loginForm.username}
                onChange={(e) => setLoginForm({ ...loginForm, username: e.target.value })}
                placeholder="Enter username"
                required
              />
            </label>
            <label>
              Password
              <input
                type="password"
                value={loginForm.password}
                onChange={(e) => setLoginForm({ ...loginForm, password: e.target.value })}
                placeholder="Enter password"
                required
              />
            </label>
            <button type="submit" className="primary-btn">
              Sign In to FreshMart
            </button>
          </form>

          <div className="demo-accounts">
            <p className="muted">Quick-fill staff accounts:</p>
            <div className="demo-buttons">
              <button
                type="button"
                onClick={() => setLoginForm({ username: 'admin', password: 'Admin@123' })}
              >
                Admin (admin)
              </button>
              <button
                type="button"
                onClick={() => setLoginForm({ username: 'cashier1', password: 'Cashier@123' })}
              >
                Cashier (cashier1)
              </button>
              <button
                type="button"
                onClick={() => setLoginForm({ username: 'stock1', password: 'Stock@123' })}
              >
                Stock Manager (stock1)
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  const activeBranch = branches.find((b) => String(b.id) === String(selectedBranchId));
  const initials = (user.full_name || user.username)
    .split(' ')
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() || '')
    .join('');

  const todayDateStr = todayReport?.report_date || new Date().toISOString().slice(0, 10);
  const todaysSales = sales.filter((s) => (s.created_at || '').slice(0, 10) === todayDateStr);
  const todaysBranchTotal = todaysSales.reduce((sum, s) => sum + Number(s.total_amount || 0), 0);

  let thirdKpiLabel = 'Units in Stock';
  let thirdKpiValue = branchInventory.reduce((sum, item) => sum + Number(item.quantity || 0), 0);
  let thirdKpiSub = inventoryReport
    ? formatRWF(inventoryReport.total_stock_valuation)
    : `${branchInventory.length} branch SKUs`;

  if (dailyReport) {
    thirdKpiLabel = "Today's Revenue";
    thirdKpiValue = formatRWF(dailyReport.total_revenue);
    thirdKpiSub = `${dailyReport.total_transactions} transactions today`;
  } else if (user.role === 'CASHIER') {
    thirdKpiLabel = "Today's Sales";
    thirdKpiValue = formatRWF(todaysBranchTotal);
    thirdKpiSub = `${todaysSales.length} sale(s) today`;
  }

  return (
    <div className={`dashboard-layout ${sidebarOpen ? '' : 'sidebar-collapsed'}`}>
      <aside className="sidebar no-print">
        <div className="sidebar-brand">
          <div className="brand-logo">
            <span className="brand-mark">FM</span>
            <div>
              <strong>FreshMart</strong>
              <small>Kigali Retail POS</small>
            </div>
          </div>
        </div>

        <nav className="sidebar-nav" aria-label="Primary navigation">
          {navSections.map((section) => (
            <div key={section.title} className="nav-section">
              <div className="nav-section-title">{section.title}</div>
              <div className="nav-items">
                {section.items.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    className={`nav-btn ${activeTab === item.id ? 'active' : ''}`}
                    onClick={() => setActiveTab(item.id)}
                  >
                    <span className="nav-icon">{NAV_ICONS[item.id]}</span>
                    <span className="nav-label">{item.label}</span>
                  </button>
                ))}
              </div>
            </div>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="sidebar-user">
            <span className="avatar-circle">{initials}</span>
            <div className="sidebar-user-meta">
              <strong>{user.full_name}</strong>
              <small>{user.role}</small>
            </div>
          </div>
          <button type="button" className="sidebar-logout-btn" onClick={handleLogout}>
            Sign Out
          </button>
        </div>
      </aside>

      <div className="workspace-main">
        <header className="navbar no-print">
          <div className="navbar-left">
            <button
              type="button"
              className="menu-toggle"
              aria-label="Toggle sidebar"
              onClick={() => setSidebarOpen((prev) => !prev)}
            >
              ☰
            </button>
            <div className="branch-select-wrap">
              <span>Branch:</span>
              <select
                value={selectedBranchId}
                onChange={(e) => {
                  setSelectedBranchId(e.target.value);
                  setCart([]);
                }}
              >
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name} ({b.code})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="navbar-right">
            <span className={`status-pill ${health?.status === 'healthy' ? 'ok' : 'down'}`}>
              {health ? `API ${health.status} · v${health.version}` : 'Connecting...'}
            </span>
            <div className="profile-chip">
              <span className="avatar-circle sm">{initials}</span>
              <span>{user.username}</span>
            </div>
          </div>
        </header>

        <section className="hero-band no-print">
          <div className="hero-header">
            <div>
              <h1>{activeNavItem ? activeNavItem.label : 'FreshMart Workspace'}</h1>
              <p>
                {activeBranch ? `${activeBranch.name} · ${activeBranch.location}` : 'Kigali Operations'}
              </p>
            </div>
            <div className="hero-actions">
              <span className="hero-role-pill">{user.role}</span>
            </div>
          </div>

          <div className="hero-kpi-grid">
            <div className="stat-card">
              <div className="stat-head">
                <span>Products in Branch</span>
                <span className="stat-icon">📦</span>
              </div>
              <strong>{branchInventory.length}</strong>
              <small>{categories.length} active categories</small>
            </div>

            <div className="stat-card">
              <div className="stat-head">
                <span>Low Stock Alerts</span>
                <span className="stat-icon">⚠️</span>
              </div>
              <strong>{lowStockCount}</strong>
              <small>At or below reorder level</small>
            </div>

            <div className="stat-card">
              <div className="stat-head">
                <span>{thirdKpiLabel}</span>
                <span className="stat-icon">💳</span>
              </div>
              <strong>{thirdKpiValue}</strong>
              <small>{thirdKpiSub}</small>
            </div>

            <div className="stat-card">
              <div className="stat-head">
                <span>Active Branch</span>
                <span className="stat-icon">🏬</span>
              </div>
              <strong>{activeBranch?.code || 'KGL'}</strong>
              <small>{branches.length} Kigali branches</small>
            </div>
          </div>
        </section>

        <main className="content">
          {banner && (
            <div className={`banner ${banner.type} no-print`}>
              <span>{banner.text}</span>
              <button onClick={() => setBanner(null)}>×</button>
            </div>
          )}

          {activeTab === 'pos' && user.role === 'CASHIER' && (
            <div className="stack">
              <div className="cashier-top-grid no-print">
                <section className="card cashier-card">
                  <h2 className="cashier-card-title">1. ADD PRODUCTS TO SHOPPING LIST</h2>
                  <form onSubmit={handleAddFromDropdown} className="stack">
                    <select
                      value={selectedPosProductId}
                      onChange={(e) => setSelectedPosProductId(e.target.value)}
                      required
                    >
                      <option value="">-- Select a product --</option>
                      {branchInventory.map((item) => (
                        <option
                          key={item.product_id}
                          value={item.product_id}
                          disabled={item.quantity === 0}
                        >
                          {item.name} — {formatRWF(item.unit_price)} (Stock: {item.quantity})
                        </option>
                      ))}
                    </select>

                    <div className="cashier-qty-add-row">
                      <input
                        type="number"
                        min="1"
                        max={
                          branchInventory.find(
                            (p) => String(p.product_id) === String(selectedPosProductId)
                          )?.quantity || 999
                        }
                        value={posQuantity}
                        onChange={(e) => setPosQuantity(e.target.value)}
                        required
                      />
                      <button
                        type="submit"
                        className="primary-btn"
                        disabled={!selectedPosProductId}
                      >
                        Add to Shopping List
                      </button>
                    </div>
                  </form>
                  <p className="muted privacy-note">
                    Customer privacy protected: no personal customer data is recorded.
                  </p>
                </section>

                <section className="card cashier-card">
                  <h2 className="cashier-card-title">2. SHOPPING LIST &amp; CHECKOUT</h2>
                  <div className="cashier-cart-table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>PRODUCT</th>
                          <th>QTY</th>
                          <th>PRICE</th>
                          <th>SUBTOTAL</th>
                        </tr>
                      </thead>
                      <tbody>
                        {cart.length === 0 ? (
                          <tr>
                            <td colSpan={4} className="muted">
                              No products added yet.
                            </td>
                          </tr>
                        ) : (
                          cart.map((item) => (
                            <tr key={item.product_id}>
                              <td>{item.name}</td>
                              <td>
                                <div className="qty-controls">
                                  <button
                                    type="button"
                                    onClick={() => updateCartQty(item.product_id, -1)}
                                  >
                                    -
                                  </button>
                                  <span>{item.quantity}</span>
                                  <button
                                    type="button"
                                    onClick={() => updateCartQty(item.product_id, 1)}
                                  >
                                    +
                                  </button>
                                  <button
                                    type="button"
                                    className="remove-item-btn"
                                    title="Remove"
                                    onClick={() => removeFromCart(item.product_id)}
                                  >
                                    ×
                                  </button>
                                </div>
                              </td>
                              <td>{formatRWF(item.unit_price)}</td>
                              <td>
                                <strong>{formatRWF(Number(item.unit_price) * item.quantity)}</strong>
                              </td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>

                  <form onSubmit={handleCheckout} className="cashier-checkout-bar">
                    <div className="cashier-total-label">
                      Total: <strong>{formatRWF(cartSummary.total)}</strong>
                    </div>
                    <select
                      value={paymentMethod}
                      onChange={(e) => setPaymentMethod(e.target.value)}
                    >
                      <option value="MOMO">Mobile Money (MoMo)</option>
                      <option value="CASH">Cash</option>
                      <option value="CARD">Card</option>
                    </select>
                    <button type="submit" className="primary-btn" disabled={cart.length === 0}>
                      Confirm Payment
                    </button>
                  </form>

                  {lastConfirmedSale && (
                    <p className="cashier-confirmed-msg">
                      Sale {lastConfirmedSale.receipt_number} confirmed!
                    </p>
                  )}
                </section>
              </div>

              <section className="card cashier-card printable-area">
                <div className="card-header">
                  <h2 className="cashier-card-title">TODAY&apos;S PAID SALES &amp; RECEIPTS</h2>
                  <div className="cashier-report-actions">
                    <span className="cashier-summary-pill">
                      {todaysSales.length} Sale(s) &bull; Total: {formatRWF(todaysBranchTotal)}
                    </span>
                    <button
                      type="button"
                      className="secondary-btn no-print"
                      onClick={() => window.print()}
                    >
                      Print Today&apos;s Report
                    </button>
                    <button
                      type="button"
                      className="primary-btn no-print"
                      onClick={() => loadWorkspaceData(user, selectedBranchId)}
                    >
                      Refresh
                    </button>
                  </div>
                </div>

                <table>
                  <thead>
                    <tr>
                      <th>RECEIPT #</th>
                      <th>TIME</th>
                      <th>PRODUCTS</th>
                      <th>PAYMENT METHOD</th>
                      <th>TOTAL</th>
                      <th className="no-print">ACTION</th>
                    </tr>
                  </thead>
                  <tbody>
                    {todaysSales.length === 0 ? (
                      <tr>
                        <td colSpan={6} className="muted">
                          No sales recorded today yet.
                        </td>
                      </tr>
                    ) : (
                      todaysSales.map((s) => (
                        <tr key={s.id}>
                          <td>{s.receipt_number}</td>
                          <td>{new Date(s.created_at).toLocaleTimeString()}</td>
                          <td>
                            {s.items.map((i) => `${i.product_name} ×${i.quantity}`).join(', ')}
                          </td>
                          <td>
                            <strong>{s.payment_method}</strong>
                          </td>
                          <td>{formatRWF(s.total_amount)}</td>
                          <td className="actions-cell no-print">
                            <button
                              type="button"
                              className="primary-btn"
                              onClick={() => setActiveReceipt(s)}
                            >
                              View
                            </button>
                            <button
                              type="button"
                              className="primary-btn"
                              onClick={() => handleReprintReceipt(s)}
                            >
                              Reprint
                            </button>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </section>
            </div>
          )}

          {activeTab === 'pos' && user.role !== 'CASHIER' && (
            <div className="grid-2">
              <section className="card">
                <h2>Add Products to Shopping List</h2>
                <p className="muted">
                  All branch products are listed below in one dropdown. Select any product and quantity to add it to the shopping list.
                </p>

                <form onSubmit={handleAddFromDropdown} className="stack">
                  <label>
                    Quick Search (Optional)
                    <input
                      placeholder="Type product name or SKU to narrow dropdown..."
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                    />
                  </label>

                  <div className="row pos-select-row">
                    <label>
                      Select Product (All Products)
                      <select
                        value={selectedPosProductId}
                        onChange={(e) => setSelectedPosProductId(e.target.value)}
                        required
                      >
                        <option value="">-- Choose a product ({filteredPosCatalog.length}) --</option>
                        {filteredPosCatalog.map((item) => (
                          <option
                            key={item.product_id}
                            value={item.product_id}
                            disabled={item.quantity === 0}
                          >
                            {item.sku} — {item.name} ({formatRWF(item.unit_price)} · Stock: {item.quantity})
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Quantity
                      <input
                        type="number"
                        min="1"
                        max={
                          filteredPosCatalog.find(
                            (p) => String(p.product_id) === String(selectedPosProductId)
                          )?.quantity || 999
                        }
                        value={posQuantity}
                        onChange={(e) => setPosQuantity(e.target.value)}
                        required
                      />
                    </label>
                  </div>

                  <button
                    type="submit"
                    className="primary-btn"
                    disabled={!selectedPosProductId}
                  >
                    Add Product to Shopping List
                  </button>
                </form>

                <hr className="section-divider" />

                <h3>All Branch Products & Prices</h3>
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>SKU</th>
                        <th>Product</th>
                        <th>Price</th>
                        <th>Stock</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredPosCatalog.map((item) => (
                        <tr key={item.product_id} className={item.low_stock ? 'row-alert' : ''}>
                          <td>{item.sku}</td>
                          <td>{item.name}</td>
                          <td>{formatRWF(item.unit_price)}</td>
                          <td>{item.quantity}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              <section className="card">
                <h2>Customer Shopping List (Confidential Checkout)</h2>
                <p className="muted">
                  Review items below, select payment method, and confirm to deduct stock and generate a receipt.
                </p>

                <form onSubmit={handleCheckout} className="stack">
                  <div className="cart-list">
                    {cart.length === 0 ? (
                      <p className="muted">Select products using the dropdowns on the left.</p>
                    ) : (
                      cart.map((item) => (
                        <div key={item.product_id} className="cart-row">
                          <div>
                            <strong>{item.name}</strong>
                            <div className="muted">
                              {formatRWF(item.unit_price)} × {item.quantity} ={' '}
                              {formatRWF(Number(item.unit_price) * item.quantity)}
                            </div>
                          </div>
                          <div className="qty-controls">
                            <button type="button" onClick={() => updateCartQty(item.product_id, -1)}>
                              -
                            </button>
                            <span>{item.quantity}</span>
                            <button type="button" onClick={() => updateCartQty(item.product_id, 1)}>
                              +
                            </button>
                            <button
                              type="button"
                              className="remove-item-btn"
                              title="Remove item"
                              onClick={() => removeFromCart(item.product_id)}
                            >
                              ×
                            </button>
                          </div>
                        </div>
                      ))
                    )}
                  </div>

                  <label>
                    Payment Method
                    <select value={paymentMethod} onChange={(e) => setPaymentMethod(e.target.value)}>
                      <option value="CASH">Cash</option>
                      <option value="MOMO">Mobile Money (MTN / Airtel)</option>
                      <option value="CARD">Card (POS Terminal)</option>
                    </select>
                  </label>

                  <div className="totals">
                    <div className="grand">
                      <span>Total to Pay</span>
                      <span>{formatRWF(cartSummary.total)}</span>
                    </div>
                  </div>

                  <button type="submit" className="primary-btn" disabled={cart.length === 0}>
                    Confirm Payment & Print Receipt
                  </button>
                </form>

                <h3>Recent Receipts</h3>
                <ul className="mini-list">
                  {sales.slice(0, 6).map((s) => (
                    <li key={s.id}>
                      <span>
                        <strong>{s.receipt_number}</strong> · {formatPaymentLabel(s.payment_method)}
                      </span>
                      <span>
                        {formatRWF(s.total_amount)}{' '}
                        <button type="button" className="link-btn" onClick={() => setActiveReceipt(s)}>
                          Receipt
                        </button>
                      </span>
                    </li>
                  ))}
                </ul>
              </section>
            </div>
          )}

          {activeTab === 'today-report' && todayReport && (
            <div className="stack printable-area">
              <div className="card-header">
                <div>
                  <h2>Today&apos;s Sales Report ({todayReport.report_date})</h2>
                  <p className="muted">
                    Cashier view scoped to today&apos;s transactions only · Prepared by {user.full_name}
                  </p>
                </div>
                <button type="button" className="primary-btn no-print" onClick={() => window.print()}>
                  Print Today&apos;s Report
                </button>
              </div>

              <section className="kpi-grid">
                <div className="card kpi">
                  <span>Report Date</span>
                  <strong>{todayReport.report_date}</strong>
                </div>
                <div className="card kpi">
                  <span>Today&apos;s Transactions</span>
                  <strong>{todayReport.total_transactions}</strong>
                </div>
                <div className="card kpi">
                  <span>Today&apos;s Total Sales</span>
                  <strong>{formatRWF(todayReport.total_revenue)}</strong>
                </div>
              </section>

              <div className="grid-2">
                <section className="card">
                  <h3>Payment Methods Today</h3>
                  {todayReport.payment_methods.length === 0 ? (
                    <p className="muted">No sales recorded today yet.</p>
                  ) : (
                    <table>
                      <thead>
                        <tr>
                          <th>Method</th>
                          <th>Transactions</th>
                          <th>Revenue</th>
                        </tr>
                      </thead>
                      <tbody>
                        {todayReport.payment_methods.map((m) => (
                          <tr key={m.payment_method}>
                            <td>{formatPaymentLabel(m.payment_method)}</td>
                            <td>{m.transactions}</td>
                            <td>{formatRWF(m.revenue)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </section>

                <section className="card">
                  <h3>Top Products Sold Today</h3>
                  {todayReport.top_products.length === 0 ? (
                    <p className="muted">No products sold today yet.</p>
                  ) : (
                    <table>
                      <thead>
                        <tr>
                          <th>SKU</th>
                          <th>Product</th>
                          <th>Units</th>
                          <th>Revenue</th>
                        </tr>
                      </thead>
                      <tbody>
                        {todayReport.top_products.map((p) => (
                          <tr key={p.product_id}>
                            <td>{p.sku}</td>
                            <td>{p.name}</td>
                            <td>{p.units_sold}</td>
                            <td>{formatRWF(p.revenue)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </section>
              </div>

              <section className="card">
                <h3>Today&apos;s Receipts ({activeBranch?.name || 'Active Branch'})</h3>
                {sales.filter((s) => s.created_at.slice(0, 10) === todayReport.report_date).length === 0 ? (
                  <p className="muted">No receipts recorded today yet.</p>
                ) : (
                  <table>
                    <thead>
                      <tr>
                        <th>Receipt #</th>
                        <th>Time</th>
                        <th>Cashier</th>
                        <th>Payment</th>
                        <th>Items</th>
                        <th>Total</th>
                      </tr>
                    </thead>
                    <tbody>
                      {sales
                        .filter((s) => s.created_at.slice(0, 10) === todayReport.report_date)
                        .map((s) => (
                          <tr key={s.id}>
                            <td>{s.receipt_number}</td>
                            <td>{new Date(s.created_at).toLocaleTimeString()}</td>
                            <td>{s.cashier_name}</td>
                            <td>{formatPaymentLabel(s.payment_method)}</td>
                            <td>{s.items.reduce((sum, i) => sum + i.quantity, 0)}</td>
                            <td>{formatRWF(s.total_amount)}</td>
                          </tr>
                        ))}
                    </tbody>
                  </table>
                )}
              </section>
            </div>
          )}

          {activeTab === 'inventory' && (
            <div className="stack">
              <div className="grid-2">
                <section className="card">
                  <div className="card-header">
                    <h2>Available Stock</h2>
                    <label className="inline-check">
                      <input
                        type="checkbox"
                        checked={showLowStockOnly}
                        onChange={(e) => setShowLowStockOnly(e.target.checked)}
                      />
                      Running Out of Stock Only
                    </label>
                  </div>
                  <table>
                    <thead>
                      <tr>
                        <th>SKU</th>
                        <th>Product</th>
                        <th>Category</th>
                        <th>Available Qty</th>
                        <th>Reorder Level</th>
                      </tr>
                    </thead>
                    <tbody>
                      {branchInventory.map((item) => (
                        <tr key={item.product_id} className={item.low_stock ? 'row-alert' : ''}>
                          <td>{item.sku}</td>
                          <td>
                            {item.name}
                            {item.low_stock && <span className="badge badge-warn">LOW STOCK</span>}
                          </td>
                          <td>{item.category}</td>
                          <td>
                            <strong>{item.quantity}</strong>
                          </td>
                          <td>{item.reorder_level}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </section>

                <div className="stack">
                  {hasPermission(user, 'inventory:receive') && (
                    <section className="card">
                      <h2>Record Newly Received Products from Supplier</h2>
                      <form onSubmit={handleDirectReceipt} className="stack">
                        <label>
                          Supplier
                          <select
                            value={receiptForm.supplier_id}
                            onChange={(e) => setReceiptForm({ ...receiptForm, supplier_id: e.target.value })}
                            required
                          >
                            <option value="">Select supplier...</option>
                            {suppliers.map((s) => (
                              <option key={s.id} value={s.id}>
                                {s.name} ({s.category})
                              </option>
                            ))}
                          </select>
                        </label>
                        <label>
                          Product
                          <select
                            value={receiptForm.product_id}
                            onChange={(e) => setReceiptForm({ ...receiptForm, product_id: e.target.value })}
                            required
                          >
                            <option value="">Select product...</option>
                            {branchInventory.map((p) => (
                              <option key={p.product_id} value={p.product_id}>
                                {p.sku} — {p.name} (Stock: {p.quantity})
                              </option>
                            ))}
                          </select>
                        </label>
                        <div className="row">
                          <label>
                            Quantity Received
                            <input
                              type="number"
                              min="1"
                              value={receiptForm.quantity}
                              onChange={(e) => setReceiptForm({ ...receiptForm, quantity: e.target.value })}
                              required
                            />
                          </label>
                          <label>
                            Unit Cost (RWF)
                            <input
                              type="number"
                              min="1"
                              value={receiptForm.unit_cost}
                              onChange={(e) => setReceiptForm({ ...receiptForm, unit_cost: e.target.value })}
                              required
                            />
                          </label>
                        </div>
                        <button type="submit" className="primary-btn">
                          Record Delivery & Add to Stock
                        </button>
                      </form>
                    </section>
                  )}

                  {hasPermission(user, 'inventory:loss') && (
                    <section className="card">
                      <h2>Record Damaged or Expired Products</h2>
                      <p className="muted">
                        Quantities recorded here are immediately subtracted from stock and saved as evidence.
                      </p>
                      <form onSubmit={handleRecordLoss} className="stack">
                        <label>
                          Product
                          <select
                            value={lossForm.product_id}
                            onChange={(e) => setLossForm({ ...lossForm, product_id: e.target.value })}
                            required
                          >
                            <option value="">Select product...</option>
                            {branchInventory.map((p) => (
                              <option key={p.product_id} value={p.product_id}>
                                {p.sku} — {p.name} (Available: {p.quantity})
                              </option>
                            ))}
                          </select>
                        </label>
                        <div className="row">
                          <label>
                            Condition
                            <select
                              value={lossForm.loss_type}
                              onChange={(e) => setLossForm({ ...lossForm, loss_type: e.target.value })}
                            >
                              <option value="DAMAGED">Damaged</option>
                              <option value="EXPIRED">Expired</option>
                            </select>
                          </label>
                          <label>
                            Quantity Lost
                            <input
                              type="number"
                              min="1"
                              value={lossForm.quantity}
                              onChange={(e) => setLossForm({ ...lossForm, quantity: e.target.value })}
                              required
                            />
                          </label>
                        </div>
                        <label>
                          Evidence / Reason
                          <input
                            value={lossForm.reason}
                            onChange={(e) => setLossForm({ ...lossForm, reason: e.target.value })}
                            placeholder="e.g., Torn packaging in transit / Past expiry date"
                            required
                          />
                        </label>
                        <button type="submit" className="danger-btn">
                          Deduct from Stock & Save Evidence
                        </button>
                      </form>
                    </section>
                  )}
                </div>
              </div>

              <section className="card">
                <h2>Pending &amp; Recent Supplier Deliveries</h2>
                <table>
                  <thead>
                    <tr>
                      <th>Ref #</th>
                      <th>Supplier</th>
                      <th>Product</th>
                      <th>Qty</th>
                      <th>Status</th>
                      <th>Received By</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {orders.map((o) => (
                      <tr key={o.id}>
                        <td>{o.order_number}</td>
                        <td>{o.supplier_name}</td>
                        <td>{o.product_name}</td>
                        <td>{o.quantity}</td>
                        <td>
                          <span className={`badge ${o.status === 'RECEIVED' ? 'badge-ok' : 'badge-warn'}`}>
                            {o.status}
                          </span>
                        </td>
                        <td>{o.received_by || '—'}</td>
                        <td>
                          {o.status === 'PENDING' && hasPermission(user, 'inventory:receive') && (
                            <button type="button" className="secondary-btn" onClick={() => handleReceivePO(o.id)}>
                              Receive Stock
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>

              <section className="card printable-area">
                <div className="card-header">
                  <div>
                    <h2>Damaged &amp; Expired Products Report (Evidence)</h2>
                    <p className="muted">
                      Documented stock deductions with evidence and loss valuation for branch audits.
                    </p>
                  </div>
                  <div className="cashier-report-actions">
                    <span className="loss-summary-pill">
                      Damaged: {losses.filter((l) => l.loss_type === 'DAMAGED').reduce((s, l) => s + l.quantity, 0)} &bull;{' '}
                      Expired: {losses.filter((l) => l.loss_type === 'EXPIRED').reduce((s, l) => s + l.quantity, 0)} &bull;{' '}
                      Loss: {formatRWF(losses.reduce((s, l) => s + Number(l.total_loss_value || 0), 0))}
                    </span>
                    <select
                      className="no-print"
                      value={lossTypeFilter}
                      onChange={(e) => setLossTypeFilter(e.target.value)}
                    >
                      <option value="ALL">All (Damaged &amp; Expired)</option>
                      <option value="DAMAGED">Damaged Only</option>
                      <option value="EXPIRED">Expired Only</option>
                    </select>
                    <button
                      type="button"
                      className="primary-btn no-print"
                      onClick={() => window.print()}
                    >
                      Print Evidence Report
                    </button>
                  </div>
                </div>

                {losses.filter((l) => lossTypeFilter === 'ALL' || l.loss_type === lossTypeFilter).length === 0 ? (
                  <p className="muted">No damaged or expired products recorded for this branch yet.</p>
                ) : (
                  <table>
                    <thead>
                      <tr>
                        <th>Evidence Ref</th>
                        <th>Date</th>
                        <th>Product</th>
                        <th>Type</th>
                        <th>Qty Deducted</th>
                        <th>Loss Value</th>
                        <th>Evidence / Reason</th>
                        <th>Recorded By</th>
                      </tr>
                    </thead>
                    <tbody>
                      {losses
                        .filter((l) => lossTypeFilter === 'ALL' || l.loss_type === lossTypeFilter)
                        .map((l) => (
                          <tr key={l.id}>
                            <td>{l.reference_number}</td>
                            <td>{new Date(l.created_at).toLocaleString()}</td>
                            <td>
                              {l.product_sku} — {l.product_name}
                            </td>
                            <td>
                              <span className="badge badge-warn">{l.loss_type}</span>
                            </td>
                            <td>
                              <strong>-{l.quantity}</strong>
                            </td>
                            <td>{formatRWF(l.total_loss_value)}</td>
                            <td>{l.reason}</td>
                            <td>{l.recorded_by}</td>
                          </tr>
                        ))}
                    </tbody>
                  </table>
                )}
              </section>
            </div>
          )}

          {activeTab === 'inv-report' && inventoryReport && (
            <div className="stack printable-area">
              <div className="card-header">
                <h2>Inventory & Damaged/Expired Evidence Report</h2>
                <button type="button" className="primary-btn" onClick={() => window.print()}>
                  Print / Export Evidence Report
                </button>
              </div>

              <section className="kpi-grid">
                <div className="card kpi">
                  <span>Total Units in Stock</span>
                  <strong>{inventoryReport.total_units_in_stock}</strong>
                </div>
                <div className="card kpi">
                  <span>Stock Valuation</span>
                  <strong>{formatRWF(inventoryReport.total_stock_valuation)}</strong>
                </div>
                <div className="card kpi">
                  <span>Low Stock Alerts</span>
                  <strong>{inventoryReport.low_stock_count}</strong>
                </div>
                <div className="card kpi">
                  <span>Damaged / Expired Units</span>
                  <strong>
                    {inventoryReport.total_damaged_units} / {inventoryReport.total_expired_units}
                  </strong>
                </div>
                <div className="card kpi">
                  <span>Total Loss Value</span>
                  <strong>{formatRWF(inventoryReport.total_loss_value)}</strong>
                </div>
              </section>

              <section className="card">
                <h3>Damaged & Expired Stock Evidence Log</h3>
                {losses.length === 0 ? (
                  <p className="muted">No damaged or expired products recorded for this branch.</p>
                ) : (
                  <table>
                    <thead>
                      <tr>
                        <th>Evidence Ref</th>
                        <th>Date</th>
                        <th>Product</th>
                        <th>Type</th>
                        <th>Qty</th>
                        <th>Loss Value</th>
                        <th>Reason</th>
                        <th>Recorded By</th>
                      </tr>
                    </thead>
                    <tbody>
                      {losses.map((l) => (
                        <tr key={l.id}>
                          <td>{l.reference_number}</td>
                          <td>{new Date(l.created_at).toLocaleString()}</td>
                          <td>
                            {l.product_sku} — {l.product_name}
                          </td>
                          <td>
                            <span className="badge badge-warn">{l.loss_type}</span>
                          </td>
                          <td>{l.quantity}</td>
                          <td>{formatRWF(l.total_loss_value)}</td>
                          <td>{l.reason}</td>
                          <td>{l.recorded_by}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </section>
            </div>
          )}

          {activeTab === 'catalog' && (
            <div className="stack">
              <div className="grid-2">
                <section className="card">
                  <h2>Create Product Category</h2>
                  <form onSubmit={handleCreateCategory} className="stack">
                    <label>
                      Category Name
                      <input
                        value={newCategoryForm.name}
                        onChange={(e) => setNewCategoryForm({ ...newCategoryForm, name: e.target.value })}
                        placeholder="e.g., Food, Drinks, Household Products"
                        required
                      />
                    </label>
                    <label>
                      Description
                      <input
                        value={newCategoryForm.description}
                        onChange={(e) =>
                          setNewCategoryForm({ ...newCategoryForm, description: e.target.value })
                        }
                        placeholder="Brief description"
                      />
                    </label>
                    <button type="submit" className="primary-btn">
                      Create Category
                    </button>
                  </form>

                  <h3>Existing Categories</h3>
                  <ul className="mini-list">
                    {categories.map((c) => (
                      <li key={c.id}>
                        <strong>{c.name}</strong>
                        <span className="muted">{c.description}</span>
                      </li>
                    ))}
                  </ul>
                </section>

                <section className="card">
                  <h2>Add Product & Set Price</h2>
                  <form onSubmit={handleCreateProduct} className="stack">
                    <div className="row">
                      <label>
                        SKU
                        <input
                          value={newProductForm.sku}
                          onChange={(e) => setNewProductForm({ ...newProductForm, sku: e.target.value })}
                          placeholder="FM-1009"
                          required
                        />
                      </label>
                      <label>
                        Category
                        <select
                          value={newProductForm.category}
                          onChange={(e) =>
                            setNewProductForm({ ...newProductForm, category: e.target.value })
                          }
                        >
                          {categories.map((c) => (
                            <option key={c.id} value={c.name}>
                              {c.name}
                            </option>
                          ))}
                        </select>
                      </label>
                    </div>
                    <label>
                      Product Name
                      <input
                        value={newProductForm.name}
                        onChange={(e) => setNewProductForm({ ...newProductForm, name: e.target.value })}
                        placeholder="e.g., Cooking Oil 5L, Rice, Sugar, Soap"
                        required
                      />
                    </label>
                    <div className="row">
                      <label>
                        Unit Price (RWF)
                        <input
                          type="number"
                          min="1"
                          value={newProductForm.unit_price}
                          onChange={(e) =>
                            setNewProductForm({ ...newProductForm, unit_price: e.target.value })
                          }
                          required
                        />
                      </label>
                      <label>
                        Initial Stock (per branch)
                        <input
                          type="number"
                          min="0"
                          value={newProductForm.initial_stock}
                          onChange={(e) =>
                            setNewProductForm({ ...newProductForm, initial_stock: e.target.value })
                          }
                        />
                      </label>
                    </div>
                    <button type="submit" className="primary-btn">
                      Add Product
                    </button>
                  </form>
                </section>
              </div>

              <section className="card">
                <h2>Manage Product Prices</h2>
                <table>
                  <thead>
                    <tr>
                      <th>SKU</th>
                      <th>Product</th>
                      <th>Category</th>
                      <th>Current Price</th>
                      <th>New Price (RWF)</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {products.map((p) => (
                      <tr key={p.id}>
                        <td>{p.sku}</td>
                        <td>{p.name}</td>
                        <td>{p.category}</td>
                        <td>{formatRWF(p.unit_price)}</td>
                        <td>
                          <input
                            type="number"
                            min="1"
                            value={priceEdits[p.id] ?? p.unit_price}
                            onChange={(e) => setPriceEdits({ ...priceEdits, [p.id]: e.target.value })}
                          />
                        </td>
                        <td>
                          <button type="button" className="secondary-btn" onClick={() => handleSavePrice(p)}>
                            Save Price
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>
            </div>
          )}

          {activeTab === 'sales-report' && dailyReport && (
            <div className="stack">
              <section className="kpi-grid">
                <div className="card kpi">
                  <span>Report Date</span>
                  <strong>{dailyReport.report_date}</strong>
                </div>
                <div className="card kpi">
                  <span>Total Transactions</span>
                  <strong>{dailyReport.total_transactions}</strong>
                </div>
                <div className="card kpi">
                  <span>Daily Revenue</span>
                  <strong>{formatRWF(dailyReport.total_revenue)}</strong>
                </div>
              </section>

              <div className="grid-2">
                <section className="card">
                  <h2>Branch Performance</h2>
                  <table>
                    <thead>
                      <tr>
                        <th>Branch</th>
                        <th>Transactions</th>
                        <th>Items Sold</th>
                        <th>Revenue</th>
                      </tr>
                    </thead>
                    <tbody>
                      {dailyReport.branches.map((b) => (
                        <tr key={b.branch_id}>
                          <td>{b.branch_name}</td>
                          <td>{b.transactions}</td>
                          <td>{b.items_sold}</td>
                          <td>{formatRWF(b.revenue)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </section>

                <section className="card">
                  <h2>Payment Method Breakdown</h2>
                  {dailyReport.payment_methods.length === 0 ? (
                    <p className="muted">No sales recorded today yet.</p>
                  ) : (
                    <table>
                      <thead>
                        <tr>
                          <th>Method</th>
                          <th>Transactions</th>
                          <th>Revenue</th>
                        </tr>
                      </thead>
                      <tbody>
                        {dailyReport.payment_methods.map((m) => (
                          <tr key={m.payment_method}>
                            <td>{formatPaymentLabel(m.payment_method)}</td>
                            <td>{m.transactions}</td>
                            <td>{formatRWF(m.revenue)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </section>
              </div>

              <section className="card">
                <h2>Top Selling Products Today</h2>
                {dailyReport.top_products.length === 0 ? (
                  <p className="muted">No products sold today yet.</p>
                ) : (
                  <table>
                    <thead>
                      <tr>
                        <th>SKU</th>
                        <th>Product</th>
                        <th>Units Sold</th>
                        <th>Revenue</th>
                      </tr>
                    </thead>
                    <tbody>
                      {dailyReport.top_products.map((p) => (
                        <tr key={p.product_id}>
                          <td>{p.sku}</td>
                          <td>{p.name}</td>
                          <td>{p.units_sold}</td>
                          <td>{formatRWF(p.revenue)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </section>
            </div>
          )}

          {activeTab === 'admin-users' && (
            <div className="stack">
              <div className="grid-2">
                <section className="card">
                  <h2>Register Cashier or Stock Manager</h2>
                  <form onSubmit={handleRegisterUser} className="stack">
                    <div className="row">
                      <label>
                        Username
                        <input
                          value={newUserForm.username}
                          onChange={(e) => setNewUserForm({ ...newUserForm, username: e.target.value })}
                          placeholder="e.g., cashier_kmt"
                          required
                        />
                      </label>
                      <label>
                        Role
                        <select
                          value={newUserForm.role}
                          onChange={(e) => setNewUserForm({ ...newUserForm, role: e.target.value })}
                        >
                          <option value="CASHIER">Cashier</option>
                          <option value="INVENTORY_MANAGER">Stock Manager</option>
                          <option value="ADMIN">Administrator</option>
                        </select>
                      </label>
                    </div>
                    <label>
                      Full Name
                      <input
                        value={newUserForm.full_name}
                        onChange={(e) => setNewUserForm({ ...newUserForm, full_name: e.target.value })}
                        placeholder="Staff member full name"
                        required
                      />
                    </label>
                    <div className="row">
                      <label>
                        Password
                        <input
                          type="password"
                          minLength={6}
                          value={newUserForm.password}
                          onChange={(e) => setNewUserForm({ ...newUserForm, password: e.target.value })}
                          required
                        />
                      </label>
                      <label>
                        Assigned Branch
                        <select
                          value={newUserForm.branch_id}
                          onChange={(e) => setNewUserForm({ ...newUserForm, branch_id: e.target.value })}
                        >
                          {branches.map((b) => (
                            <option key={b.id} value={b.id}>
                              {b.name}
                            </option>
                          ))}
                        </select>
                      </label>
                    </div>
                    <button type="submit" className="primary-btn">
                      Register Staff Account
                    </button>
                  </form>
                </section>

                <section className="card">
                  <h2>Staff Accounts & Permissions</h2>
                  <table>
                    <thead>
                      <tr>
                        <th>User</th>
                        <th>Role</th>
                        <th>Status</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {users.map((u) => (
                        <tr key={u.id}>
                          <td>
                            <strong>{u.username}</strong>
                            <div className="muted">{u.full_name}</div>
                          </td>
                          <td>{u.role}</td>
                          <td>
                            <span className={`badge ${u.is_active ? 'badge-ok' : 'badge-warn'}`}>
                              {u.is_active ? 'ACTIVE' : 'DISABLED'}
                            </span>
                          </td>
                          <td className="actions-cell">
                            <button type="button" onClick={() => setEditingUser({ ...u })}>
                              Permissions
                            </button>
                            <button type="button" onClick={() => handleToggleUserActive(u)}>
                              {u.is_active ? 'Disable' : 'Enable'}
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>

                  {editingUser && (
                    <div className="perm-editor">
                      <h3>Edit Permissions: {editingUser.username}</h3>
                      <div className="perm-grid">
                        {allPermissions.map((perm) => (
                          <label key={perm} className="inline-check">
                            <input
                              type="checkbox"
                              checked={editingUser.permissions.includes(perm)}
                              onChange={() => toggleEditingPermission(perm)}
                            />
                            {perm}
                          </label>
                        ))}
                      </div>
                      <div className="actions-cell">
                        <button type="button" className="primary-btn" onClick={handleSavePermissions}>
                          Save Permissions
                        </button>
                        <button type="button" onClick={() => setEditingUser(null)}>
                          Cancel
                        </button>
                      </div>
                    </div>
                  )}
                </section>
              </div>

              <section className="card">
                <div className="card-header">
                  <h2>Employee Activity Monitor</h2>
                  <span className="muted">{activityLogs.length} recent events</span>
                </div>
                <div className="activity-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Time</th>
                        <th>User</th>
                        <th>Role</th>
                        <th>Action</th>
                        <th>Details</th>
                      </tr>
                    </thead>
                    <tbody>
                      {activityLogs.map((log) => (
                        <tr key={log.id}>
                          <td>{new Date(log.created_at).toLocaleString()}</td>
                          <td>{log.username}</td>
                          <td>{log.role}</td>
                          <td>
                            <span className="badge badge-silver">{log.action}</span>
                          </td>
                          <td>{log.details}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </div>
          )}
        </main>
      </div>

      {activeReceipt && (
        <div className="modal-backdrop" onClick={() => setActiveReceipt(null)}>
          <div className="receipt-modal" onClick={(e) => e.stopPropagation()}>
            <h2>FreshMart Kigali — Official Receipt</h2>
            <p className="muted">{activeReceipt.branch_name}</p>
            <div className="receipt-meta">
              <div>Receipt: {activeReceipt.receipt_number}</div>
              <div>Date: {new Date(activeReceipt.created_at).toLocaleString()}</div>
              <div>Cashier: {activeReceipt.cashier_name}</div>
              <div>Payment: {formatPaymentLabel(activeReceipt.payment_method)}</div>
            </div>
            <table>
              <thead>
                <tr>
                  <th>Item</th>
                  <th>Qty</th>
                  <th>Price</th>
                  <th>Total</th>
                </tr>
              </thead>
              <tbody>
                {activeReceipt.items.map((item) => (
                  <tr key={item.product_id}>
                    <td>{item.product_name}</td>
                    <td>{item.quantity}</td>
                    <td>{formatRWF(item.unit_price)}</td>
                    <td>{formatRWF(item.line_total)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="totals">
              <div className="grand">
                <span>TOTAL PAID</span>
                <span>{formatRWF(activeReceipt.total_amount)}</span>
              </div>
            </div>
            <p className="muted">Thank you for shopping at FreshMart Kigali!</p>
            <div className="actions-cell">
              <button type="button" className="primary-btn" onClick={() => window.print()}>
                Print Receipt
              </button>
              <button type="button" onClick={() => setActiveReceipt(null)}>
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
