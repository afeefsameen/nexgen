import { AlertCircle, HelpCircle, Loader2, Shield } from "lucide-react";
import { FormEvent, useState } from "react";

const LAST_FIRM_KEY = "nexgile_last_firm_id";
const IS_DEV = Boolean((import.meta as unknown as { env?: { DEV?: boolean } }).env?.DEV);

const DEV_PERSONAS = [
  { label: "Elena Vance (Client & Plan Sponsor)", firm: "alpha-wealth", code: "mock:client@alpha.test:mfa" },
  { label: "Marcus Sterling (Lead Advisor)", firm: "alpha-wealth", code: "mock:advisor@alpha.test:mfa" },
  { label: "Nadia Patel (Compliance — Read-Only)", firm: "alpha-wealth", code: "mock:compliance@alpha.test:mfa" },
];

export function SignInScreen({
  onLogin,
  error,
  loading,
}: {
  onLogin: (firmSlug: string, oidcCode: string) => void;
  error: string | null;
  loading: boolean;
}) {
  const [firmId, setFirmId] = useState(() => {
    try {
      return localStorage.getItem(LAST_FIRM_KEY) ?? "";
    } catch {
      return "";
    }
  });
  const [showHelp, setShowHelp] = useState(false);

  const handleSsoSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (loading || !firmId.trim()) return;
    const cleanFirm = firmId.trim();
    try {
      localStorage.setItem(LAST_FIRM_KEY, cleanFirm);
    } catch {
      // Ignore storage errors in restricted contexts
    }
    if (IS_DEV) {
      onLogin(cleanFirm, "mock:client@alpha.test:mfa");
    } else {
      window.location.assign(`/api/v1/auth/sso/authorize?firm_id=${encodeURIComponent(cleanFirm)}`);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#F5F6FA] px-4 dark:bg-[#0B1220]">
      <div className="animate-section w-full max-w-md rounded-2xl border border-slate-200/90 bg-white p-8 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#131147] text-white">
            <Shield className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-semibold text-[#131147] dark:text-white">WealthAgent</h1>
            <p className="text-xs text-slate-500">Private Wealth & Institutional Portal</p>
          </div>
        </div>

        <form onSubmit={handleSsoSubmit} className="mt-6 space-y-4">
          <div>
            <label
              htmlFor="firm-id-input"
              className="block text-xs font-semibold text-slate-700 dark:text-slate-300"
            >
              Firm ID
            </label>
            <input
              id="firm-id-input"
              value={firmId}
              onChange={(e) => setFirmId(e.target.value)}
              placeholder="e.g. alpha-wealth"
              required
              autoComplete="organization"
              className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm outline-none focus:border-[#5B4CE6] dark:border-slate-700 dark:bg-slate-800"
            />
            <p className="mt-1.5 text-[11px] text-slate-500">
              Found in your welcome email or provided by your advisory team.
            </p>
          </div>

          {error && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={loading || !firmId.trim()}
            className="inline-flex w-full items-center justify-center gap-2 rounded-full bg-[#5B4CE6] py-2.5 text-sm font-medium text-white shadow-xs transition hover:bg-[#4b3cd4] disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            {loading ? "Redirecting to SSO..." : "Sign in with SSO"}
          </button>
        </form>

        <div className="mt-5 flex items-center justify-between text-xs text-slate-500">
          <button
            type="button"
            onClick={() => setShowHelp((v) => !v)}
            className="inline-flex items-center gap-1 font-medium text-[#5B4CE6] hover:underline"
          >
            <HelpCircle className="h-3.5 w-3.5" />
            Trouble signing in?
          </button>
          <div className="flex gap-3">
            <a href="#privacy" className="hover:text-slate-800 dark:hover:text-slate-200">
              Privacy
            </a>
            <a href="#terms" className="hover:text-slate-800 dark:hover:text-slate-200">
              Terms
            </a>
          </div>
        </div>

        {showHelp && (
          <div className="mt-3 rounded-xl bg-[#F5F6FA] p-3 text-xs text-slate-600 dark:bg-slate-800 dark:text-slate-300">
            Verify your Firm ID with your advisor. If your session expired or your account is locked,
            contact your firm administrator to restore SSO and MFA access.
          </div>
        )}

        {IS_DEV && (
          <div className="mt-6 border-t border-slate-200 pt-4 dark:border-slate-800">
            <p className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
              Local Dev Personas
            </p>
            <div className="mt-2 space-y-1.5">
              {DEV_PERSONAS.map((p) => (
                <button
                  key={p.code}
                  type="button"
                  disabled={loading}
                  onClick={() => {
                    setFirmId(p.firm);
                    try {
                      localStorage.setItem(LAST_FIRM_KEY, p.firm);
                    } catch {
                      // ignore
                    }
                    onLogin(p.firm, p.code);
                  }}
                  className="w-full rounded-lg border border-slate-200 px-3 py-1.5 text-left text-xs font-medium hover:bg-slate-50 disabled:opacity-50 dark:border-slate-700 dark:hover:bg-slate-800"
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
