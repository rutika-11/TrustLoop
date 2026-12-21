import { lazy, Suspense } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { NotificationProvider } from './context/NotificationContext';
import AppShell from './components/layout/AppShell';
import ProtectedRoute from './components/layout/ProtectedRoute';
import LandingPage from './pages/LandingPage';
import AuthPage from './pages/AuthPage';

const DashboardPage = lazy(() => import('./pages/DashboardPage'));
const FraudDetectionPage = lazy(() => import('./pages/FraudDetectionPage'));
const FraudNetworkPage = lazy(() => import('./pages/FraudNetworkPage'));
const LoanSecurityPage = lazy(() => import('./pages/LoanSecurityPage'));
const RiskReportsPage = lazy(() => import('./pages/RiskReportsPage'));
const AnalysisHistoryPage = lazy(() => import('./pages/AnalysisHistoryPage'));
const NotificationsPage = lazy(() => import('./pages/NotificationsPage'));
const ProfileSettingsPage = lazy(() => import('./pages/ProfileSettingsPage'));
const AdminDashboardPage = lazy(() => import('./pages/AdminDashboardPage'));

function PageLoader() {
  return (
    <div className="flex min-h-[240px] items-center justify-center text-sm text-slate-500">
      <span className="mr-2 h-4 w-4 animate-spin rounded-full border-2 border-ocean-900 border-t-transparent" />
      Loading workspace...
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <NotificationProvider>
          <Suspense fallback={<PageLoader />}>
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/auth" element={<AuthPage />} />
              <Route path="/login" element={<Navigate to="/auth?mode=login" replace />} />
              <Route path="/register" element={<Navigate to="/auth?mode=register" replace />} />

              <Route
                element={
                  <ProtectedRoute>
                    <AppShell />
                  </ProtectedRoute>
                }
              >
                <Route path="/dashboard" element={<DashboardPage />} />
                <Route path="/fraud-detection" element={<FraudDetectionPage />} />
                <Route path="/loan-security" element={<LoanSecurityPage />} />
                <Route path="/fraud-network" element={<FraudNetworkPage />} />
                <Route path="/reports" element={<RiskReportsPage />} />
                <Route path="/reports/:id" element={<RiskReportsPage />} />
                <Route path="/history" element={<AnalysisHistoryPage />} />
                <Route path="/notifications" element={<NotificationsPage />} />
                <Route path="/settings" element={<ProfileSettingsPage />} />
                <Route
                  path="/admin"
                  element={
                    <ProtectedRoute requiredRole="admin">
                      <AdminDashboardPage />
                    </ProtectedRoute>
                  }
                />
              </Route>

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </NotificationProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
