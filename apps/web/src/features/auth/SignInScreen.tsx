import { Shield } from "lucide-react";
import { FormEvent, useState } from "react";

const DEV_PERSONAS = [
  {
    label: "Elena Vance (Client & Plan Sponsor)",
    firm: "alpha-wealth",
    code: "mock:client@alpha.test:mfa",
  },
  {
    label: "Marcus Sterling (Lead Advisor)",
    firm: "alpha-wealth",
    code: "mock:advisor@alpha.test:mfa",
  },
  {
    label: "Nadia Patel (Compliance — Read-Only)",
    firm: "alpha-wealth",
    code: "mock:compliance@alpha.test:mfa",
  },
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
  const [firmSlug, setFirmSlug] = useState("alpha-wealth");
  const [oidcCode, setOidcCode] = useState("mock:client@alpha.test:mfa");

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    onLogin(firmSlug, oidcCode);
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#F3F6F8] px-4 dark:bg-[#0B1220]">
      <div className="w-full max-w-md rounded-2xl border border-slate-200/90 bg-white p-8 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#14213D] text-white">
            <Shield className="h-5 w-5" />
          </div>
          <div>
            <h1 className="font-serif text-xl font-semibold text-[#14213D] dark:text-white">
              Nexgile-WealthAgent
            </h1>
            <p className="text-xs text-slate-500">Private Wealth & Institutional Portal</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
              Firm Identifier
            </label>
            <input
              value={firmSlug}
              onChange={(e) => setFirmSlug(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-[#0F6E6A] dark:border-slate-700 dark:bg-slate-800"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
              OIDC Verification Token (Dev Mock)
            </label>
            <input
              value={oidcCode}
              onChange={(e) => setOidcCode(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-[#0F6E6A] dark:border-slate-700 dark:bg-slate-800"
            />
          </div>

          {error && (
            <p role="alert" className="text-xs font-medium text-rose-700 dark:text-rose-400">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-lg bg-[#14213D] py-2.5 text-sm font-medium text-white hover:bg-[#1d2f56] disabled:opacity-60 dark:bg-[#0F6E6A]"
          >
            {loading ? "Signing in..." : "Sign In"}
          </button>
        </form>

        <div className="mt-6 border-t border-slate-200 pt-4 dark:border-slate-800">
          <p className="text-xs font-medium text-slate-500">Quick Dev Personas (Test Data)</p>
          <div className="mt-2 space-y-1.5">
            {DEV_PERSONAS.map((p) => (
              <button
                key={p.code}
                type="button"
                onClick={() => {
                  setFirmSlug(p.firm);
                  setOidcCode(p.code);
                  onLogin(p.firm, p.code);
                }}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-left text-xs font-medium hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
