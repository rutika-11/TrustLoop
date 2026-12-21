import { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  Bell,
  FileText,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Network,
  Settings,
  ShieldAlert,
  Smartphone,
  UserCog,
  X,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useNotifications } from '../../context/NotificationContext';
import BrandLogo from '../ui/BrandLogo';
import StatusBadge from '../ui/StatusBadge';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/fraud-detection', label: 'Fraud Detection', icon: ShieldAlert },
  { to: '/loan-security', label: 'Loan App Security', icon: Smartphone },
  { to: '/fraud-network', label: 'Fraud Network', icon: Network },
  { to: '/reports', label: 'Risk Reports', icon: FileText },
  { to: '/history', label: 'Analysis History', icon: History },
  { to: '/notifications', label: 'Notifications', icon: Bell, showUnread: true },
  { to: '/settings', label: 'Profile & Settings', icon: Settings },
];

export default function AppShell() {
  const { user, logout } = useAuth();
  const { unreadCount } = useNotifications();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    navigate('/');
  };

  const navContent = (
    <div className="flex h-full flex-col bg-ocean-900 text-slate-200">
      <div className="flex h-16 items-center justify-between border-b border-ocean-800 px-5">
        <BrandLogo dark />
        <button
          type="button"
          className="rounded-md p-1.5 text-slate-300 hover:bg-ocean-800 lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation menu"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-5">
        {NAV_ITEMS.map(({ to, label, icon: Icon, showUnread }) => (
          <NavLink
            key={to}
            to={to}
            onClick={() => setSidebarOpen(false)}
            className={({ isActive }) =>
              `flex items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? 'border-l-2 border-champagne-400 bg-ocean-800 text-white'
                  : 'border-l-2 border-transparent text-slate-300 hover:bg-ocean-800/60 hover:text-white'
              }`
            }
          >
            <span className="flex items-center gap-3">
              <Icon className="h-4 w-4 shrink-0" />
              {label}
            </span>
            {showUnread && unreadCount > 0 && (
              <span className="rounded-full bg-champagne-400 px-2 py-0.5 font-mono text-[10px] font-semibold text-ocean-950">
                {unreadCount}
              </span>
            )}
          </NavLink>
        ))}

        {user?.role === 'admin' && (
          <NavLink
            to="/admin"
            onClick={() => setSidebarOpen(false)}
            className={({ isActive }) =>
              `mt-4 flex items-center gap-3 rounded-lg border-t border-ocean-800 px-3 py-2.5 pt-4 text-sm font-medium transition-colors ${
                isActive ? 'text-champagne-300' : 'text-slate-300 hover:text-white'
              }`
            }
          >
            <UserCog className="h-4 w-4" />
            Admin Dashboard
          </NavLink>
        )}
      </nav>

      <div className="border-t border-ocean-800 p-4">
        <div className="mb-3 rounded-lg bg-ocean-950/60 px-3 py-2.5">
          <p className="truncate text-sm font-medium text-white">{user?.full_name}</p>
          <p className="truncate text-xs text-slate-400">{user?.email}</p>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center justify-center gap-2 rounded-lg border border-ocean-700 px-3 py-2 text-xs font-medium text-slate-200 transition-colors hover:bg-ocean-800"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slatebg">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 lg:block">{navContent}</aside>

      {/* Mobile Drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-ocean-950/50"
            onClick={() => setSidebarOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-50 w-64 max-w-[80vw]">{navContent}</aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="rounded-md p-2 text-slate-600 hover:bg-surface lg:hidden"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden items-center gap-2 text-xs text-slate-500 sm:flex">
              <Activity className="h-3.5 w-3.5 text-ocean-700" />
              <span>TrustLoop Financial Fraud &amp; Loan Security Platform</span>
            </div>
          </div>
          <div className="flex items-center gap-2.5">
            <StatusBadge tone="champagne">Role: {user?.role}</StatusBadge>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
