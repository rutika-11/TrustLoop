import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import AppShell from './components/layout/AppShell';
import ProtectedRoute from './components/layout/ProtectedRoute';
import LandingPage from './pages/LandingPage';
import AuthPage from './pages/AuthPage';
import DashboardPage from './pages/DashboardPage';
import ProfileSettingsPage from './pages/ProfileSettingsPage';
import ModulePlaceholderPage from './pages/ModulePlaceholderPage';

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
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
            <Route
              path="/fraud-detection"
              element={
                <ModulePlaceholderPage
                  title="Financial Fraud Detection"
                  phase="Phase 2"
                  description="UPI ID analysis, bank account risk assessment, transaction pattern detection, and rule + Scikit-learn + NetworkX agents will be implemented here."
                />
              }
            />
            <Route
              path="/loan-security"
              element={
                <ModulePlaceholderPage
                  title="Loan App Security Analysis"
                  phase="Phase 3"
                  description="Lending partner registry verification, mobile permission auditing, hidden fee/APR calculation, document upload, and privacy analysis will be implemented here."
                />
              }
            />
            <Route
              path="/fraud-network"
              element={
                <ModulePlaceholderPage
                  title="Fraud Network Visualisation"
                  phase="Phase 3"
                  description="Interactive graph explorer rendered directly from NetworkX analysis over the shared entity_relationships PostgreSQL table."
                />
              }
            />
            <Route
              path="/reports"
              element={
                <ModulePlaceholderPage
                  title="Risk Analysis Reports"
                  phase="Phase 3"
                  description="Detailed risk breakdown, evidence provenance, confidence scores, limitations, and JSON/CSV export."
                />
              }
            />
            <Route
              path="/history"
              element={
                <ModulePlaceholderPage
                  title="Analysis History"
                  phase="Phase 3"
                  description="Searchable history of your completed analyses paired with persisted per-agent execution traces."
                />
              }
            />
            <Route
              path="/notifications"
              element={
                <ModulePlaceholderPage
                  title="Notifications"
                  phase="Phase 4"
                  description="Real-time alerts generated from high-risk detections and community report moderation updates."
                />
              }
            />
            <Route path="/settings" element={<ProfileSettingsPage />} />
            <Route
              path="/admin"
              element={
                <ProtectedRoute requiredRole="admin">
                  <ModulePlaceholderPage
                    title="Admin Dashboard"
                    phase="Phase 4"
                    description="Moderation workflow for unverified community reports, user oversight, and immutable audit logs."
                  />
                </ProtectedRoute>
              }
            />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
