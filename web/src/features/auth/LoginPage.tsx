import { Eye, EyeOff, LockKeyhole, Smartphone } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { ApiError } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Wordmark } from "@/components/Logo";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Display";
import { Field, Input } from "@/components/ui/Form";

function BrandedLoadingScreen({ leaving }: { leaving: boolean }) {
  return (
    <main className={`fixed inset-0 z-50 flex min-h-screen flex-col items-center justify-center bg-cream text-center transition-opacity duration-300 ${leaving ? "opacity-0" : "animate-fade-in opacity-100"}`} role="status" aria-live="polite" aria-busy="true">
      <Wordmark className="w-44 sm:w-52" />
      <span className="mt-10 h-10 w-10 animate-spin rounded-full border-[3px] border-forest/15 border-t-forest motion-reduce:animate-none" aria-hidden />
      <p className="mt-5 text-sm font-medium text-ink">Preparing your dashboard...</p>
      <p className="mt-1 text-xs text-ink-muted">Smart Tamarind Care</p>
    </main>
  );
}

export function LoginPage() {
  const { user, signIn, endedReason } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [errors, setErrors] = useState<{ email?: string; password?: string }>({});
  const [failure, setFailure] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const [preparing, setPreparing] = useState(false);
  const [leaving, setLeaving] = useState(false);

  const from = (location.state as { from?: string } | null)?.from ?? "/";
  useEffect(() => {
    if (!preparing) return;
    let exitTimer = 0;
    const minimumTimer = window.setTimeout(() => {
      setLeaving(true);
      exitTimer = window.setTimeout(() => navigate(from, { replace: true }), 300);
    }, 5000);
    return () => {
      window.clearTimeout(minimumTimer);
      window.clearTimeout(exitTimer);
    };
  }, [preparing, from, navigate]);

  if (preparing) return <BrandedLoadingScreen leaving={leaving} />;
  if (user) return <Navigate to={from} replace />;

  async function submit(event: FormEvent) {
    event.preventDefault();
    const next: typeof errors = {};
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) next.email = "Enter a valid email address.";
    if (!password) next.password = "Enter your password.";
    setErrors(next);
    setFailure(null);
    if (next.email || next.password) return;
    setBusy(true);
    try {
      await signIn(email, password);
      setPreparing(true);
    } catch (error) {
      setFailure(error instanceof ApiError ? error : new ApiError(0, "UNKNOWN", "Sign-in failed. Try again."));
      setPassword("");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
      <section className="relative hidden bg-forest lg:flex lg:flex-col lg:justify-between lg:p-12">
        <div className="relative">
          <Wordmark inverse className="w-48" />
          <p className="mt-2 text-sm text-cream/70">Smart Tamarind Care</p>
        </div>
        <div className="relative max-w-md">
          <p className="text-2xs font-semibold uppercase tracking-[0.18em] text-[#D8C08A]">ADMINISTRATOR ACCESS</p>
          <h1 className="mt-3 text-3xl font-semibold leading-tight text-cream">Welcome to VANE Admin</h1>
          <p className="mt-4 text-[15px] leading-relaxed text-cream/75">Manage tree records, field maps, images, assessments, users, and application releases in one place.</p>
        </div>
        <p className="relative text-xs text-cream/45">VANE Admin</p>
      </section>

      <section className="flex items-center justify-center bg-cream px-4 py-12 sm:px-8">
        <div className="w-full max-w-sm">
          <div className="mb-8 lg:hidden">
            <Wordmark className="w-40 sm:w-44" />
            <p className="mt-1 text-sm text-ink-muted">Smart Tamarind Care</p>
            <p className="mt-5 text-2xs font-semibold uppercase tracking-[0.16em] text-forest">ADMINISTRATOR ACCESS</p>
          </div>
          <h2 className="text-2xl font-semibold">Welcome to VANE Admin</h2>
          <p className="mt-1 text-sm leading-relaxed text-ink-muted">Manage tree records, field maps, images, assessments, users, and application releases in one place.</p>

          {endedReason && !failure ? <Notice className="mt-6" tone="sky" icon={LockKeyhole}>{endedReason}</Notice> : null}
          {failure ? (
            <Notice className="mt-6" tone={failure.code === "WEB_ADMIN_ONLY" ? "sky" : "red"} icon={failure.code === "WEB_ADMIN_ONLY" ? Smartphone : LockKeyhole}>
              {failure.message}
            </Notice>
          ) : null}

          <form className="mt-6 space-y-4" onSubmit={submit} noValidate>
            <Field label="Email" error={errors.email}>
              {(props) => <Input {...props} type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@example.com" autoFocus />}
            </Field>
            <Field label="Password" error={errors.password}>
              {(props) => (
                <div className="relative">
                  <Input {...props} type={showPassword ? "text" : "password"} autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} className="pr-11" />
                  <button type="button" onClick={() => setShowPassword((v) => !v)} aria-label={showPassword ? "Hide password" : "Show password"} aria-pressed={showPassword} className="absolute right-1 top-1/2 flex h-8 w-9 -translate-y-1/2 items-center justify-center rounded-md text-ink-faint hover:bg-sand hover:text-ink">
                    {showPassword ? <EyeOff className="h-4 w-4" aria-hidden /> : <Eye className="h-4 w-4" aria-hidden />}
                  </button>
                </div>
              )}
            </Field>
          <Button type="submit" variant="primary" className="w-full" loading={busy || preparing}>{busy || preparing ? "Signing in..." : "Sign in"}</Button>
          </form>
        </div>
      </section>
    </div>
  );
}
