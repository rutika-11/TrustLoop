import { useState } from 'react';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { AlertCircle, ArrowLeft, Lock } from 'lucide-react';
import BrandLogo from '../components/ui/BrandLogo';
import { useAuth } from '../context/AuthContext';

export default function AuthPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialMode = searchParams.get('mode') === 'register' ? 'register' : 'login';

  const [mode, setMode] = useState(initialMode);
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const { login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTarget = location.state?.from?.pathname || '/dashboard';

  const switchMode = (nextMode) => {
    setMode(nextMode);
    setError('');
    setSearchParams({ mode: nextMode });
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError('');

    if (mode === 'register') {
      if (fullName.trim().length < 2) {
        setError('Please enter your full name (at least 2 characters).');
        return;
      }
      if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
        setError('Password must be at least 8 characters and include a letter and a number.');
        return;
      }
    }

    setSubmitting(true);
    try {
      if (mode === 'register') {
        await register({ fullName: fullName.trim(), email: email.trim(), password });
      } else {
        await login({ email: email.trim(), password });
      }
      navigate(redirectTarget, { replace: true });
    } catch (err) {
      setError(err.message || 'Authentication failed. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-slatebg lg:flex-row">
      {/* Left Brand Panel */}
      <div className="hidden w-full max-w-lg flex-col justify-between bg-ocean-900 p-10 text-white lg:flex">
        <div>
          <Link to="/">
            <BrandLogo dark />
          </Link>
          <h1 className="mt-12 text-3xl font-semibold leading-tight tracking-tight">
            Trusted fraud intelligence starts with verified identity and clean evidence.
          </h1>
          <p className="mt-4 text-sm leading-relaxed text-slate-300">
            Sign in to access your TrustLoop security workspace, manage risk analyses, and review
            transparent provenance reports across payment scams and loan applications.
          </p>
        </div>

        <div className="rounded-lg border border-ocean-700 bg-ocean-950/50 p-4">
          <div className="flex items-center gap-2 text-xs font-medium text-champagne-300">
            <Lock className="h-3.5 w-3.5" />
            Security Architecture
          </div>
          <p className="mt-1.5 text-xs leading-relaxed text-slate-300">
            Passwords are hashed with Argon2. Sessions use short-lived JWT access tokens paired with
            rotating, revocable refresh tokens stored in PostgreSQL.
          </p>
        </div>
      </div>

      {/* Right Auth Form Panel */}
      <div className="flex flex-1 flex-col items-center justify-center px-4 py-10 sm:px-8">
        <div className="w-full max-w-md">
          <Link
            to="/"
            className="mb-6 inline-flex items-center gap-1.5 text-xs font-medium text-slate-600 hover:text-ocean-900"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to home
          </Link>

          <div className="mb-6 lg:hidden">
            <BrandLogo />
          </div>

          <div className="card p-6 sm:p-8">
            <div className="mb-6 grid grid-cols-2 rounded-lg bg-surface p-1">
              <button
                type="button"
                onClick={() => switchMode('login')}
                className={`rounded-md py-2 text-sm font-medium transition-colors ${
                  mode === 'login'
                    ? 'bg-white text-ocean-900 shadow-sm'
                    : 'text-slate-600 hover:text-ocean-900'
                }`}
              >
                Sign in
              </button>
              <button
                type="button"
                onClick={() => switchMode('register')}
                className={`rounded-md py-2 text-sm font-medium transition-colors ${
                  mode === 'register'
                    ? 'bg-white text-ocean-900 shadow-sm'
                    : 'text-slate-600 hover:text-ocean-900'
                }`}
              >
                Create account
              </button>
            </div>

            <h2 className="text-lg font-semibold text-ocean-900">
              {mode === 'login' ? 'Sign in to TrustLoop' : 'Create your TrustLoop account'}
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              {mode === 'login'
                ? 'Enter your credentials to open your workspace.'
                : 'Start protecting against UPI scams and fraudulent loan apps.'}
            </p>

            {error && (
              <div
                role="alert"
                className="mt-4 flex items-start gap-2.5 rounded-lg border border-red-200 bg-risk-high-bg p-3 text-xs text-risk-high"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="mt-5 space-y-4">
              {mode === 'register' && (
                <div>
                  <label
                    htmlFor="full-name"
                    className="mb-1.5 block text-xs font-medium text-slate-700"
                  >
                    Full name
                  </label>
                  <input
                    id="full-name"
                    type="text"
                    required
                    autoComplete="name"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    className="input-field"
                    placeholder="e.g. Aarav Mehta"
                  />
                </div>
              )}

              <div>
                <label htmlFor="email" className="mb-1.5 block text-xs font-medium text-slate-700">
                  Email address
                </label>
                <input
                  id="email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="input-field"
                  placeholder="you@example.com"
                />
              </div>

              <div>
                <label
                  htmlFor="password"
                  className="mb-1.5 block text-xs font-medium text-slate-700"
                >
                  Password
                </label>
                <input
                  id="password"
                  type="password"
                  required
                  autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="input-field"
                  placeholder={mode === 'register' ? 'Min 8 chars, letter & number' : 'Enter password'}
                />
              </div>

              <button type="submit" disabled={submitting} className="btn-primary w-full">
                {submitting
                  ? mode === 'login'
                    ? 'Signing in...'
                    : 'Creating account...'
                  : mode === 'login'
                    ? 'Sign in'
                    : 'Create account'}
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}
