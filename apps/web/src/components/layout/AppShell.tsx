import { LogOut, Menu, Moon, Search, Sun, X } from "lucide-react";
import { ReactNode, useEffect, useState } from "react";
import type { UserGroup, UserMe } from "../../api/client";

export type NavRoute =
  | "home"
  | "tax"
  | "retirement"
  | "participant"
  | "advisor"
  | "documents"
  | "messages"
  | "reports"
  | "approvals"
  | "audit"
  | "jobs";

interface NavItem {
  id: NavRoute;
  label: string;
}

const SIDEBAR_NAV: NavItem[] = [
  { id: "home", label: "Wealth dashboard" },
  { id: "tax", label: "Tax, estate and giving" },
  { id: "retirement", label: "Retirement plans" },
  { id: "participant", label: "Participant and education" },
  { id: "advisor", label: "Advisor workstation" },
  { id: "documents", label: "Documents" },
  { id: "messages", label: "Messages" },
  { id: "reports", label: "Reports" },
];

export function AppShell({
  user,
  route,
  onNavigate,
  onSwitchWorkspace,
  onLogout,
  searchQuery,
  onSearchChange,
  children,
}: {
  user: UserMe;
  route: NavRoute;
  onNavigate: (r: NavRoute) => void;
  onSwitchWorkspace: (g: UserGroup) => void;
  onLogout: () => void;
  searchQuery?: string;
  onSearchChange?: (q: string) => void;
  children: ReactNode;
}) {
  const [dark, setDark] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  return (
    <div className="flex min-h-screen bg-[#F5F6FA] text-[#111827] dark:bg-[#0B1220] dark:text-[#F3F6F8]">
      {/* Deep Midnight-Indigo Sidebar */}
      <aside
        className={`${
          mobileOpen ? "fixed inset-y-0 left-0 z-40 flex" : "hidden lg:flex"
        } w-60 shrink-0 flex-col justify-between bg-[#131147] px-3.5 py-6 text-white`}
      >
        <div>
          <div className="flex items-center justify-between px-3">
            <span className="text-xl font-semibold tracking-tight text-white">WealthAgent</span>
            <button
              type="button"
              aria-label="Close navigation"
              onClick={() => setMobileOpen(false)}
              className="rounded p-1 text-white/70 hover:text-white lg:hidden"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          <nav aria-label="Primary navigation" className="mt-7 space-y-1">
            {SIDEBAR_NAV.map((item) => {
              const active = route === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    onNavigate(item.id);
                    setMobileOpen(false);
                  }}
                  className={`block w-full rounded-xl px-3.5 py-2.5 text-left text-sm transition ${
                    active
                      ? "bg-[#5B4CE6] font-medium text-white shadow-xs"
                      : "text-white/75 hover:bg-white/10 hover:text-white"
                  }`}
                >
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>

        {/* Footer Controls */}
        <div className="space-y-3 border-t border-white/15 pt-4 text-xs">
          <div className="px-2">
            <p className="truncate font-medium text-white">{user.full_name}</p>
            <p className="truncate text-white/60 capitalize">{user.active_user_group} workspace</p>
          </div>

          {user.available_user_groups.length > 1 && (
            <div className="px-2">
              <select
                aria-label="Switch workspace"
                value={user.active_user_group}
                onChange={(e) => onSwitchWorkspace(e.target.value as UserGroup)}
                className="w-full rounded-lg border border-white/20 bg-[#1D1963] px-2 py-1.5 text-xs text-white outline-none"
              >
                {user.available_user_groups.map((g) => (
                  <option key={g} value={g}>
                    {g.charAt(0).toUpperCase() + g.slice(1)}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="flex items-center justify-between px-2 pt-1">
            <button
              type="button"
              aria-label="Toggle dark mode"
              onClick={() => setDark((d) => !d)}
              className="inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-white/75 hover:bg-white/10 hover:text-white"
            >
              {dark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
              <span>{dark ? "Light" : "Dark"}</span>
            </button>
            <button
              type="button"
              onClick={onLogout}
              className="inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-white/75 hover:bg-white/10 hover:text-white"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span>Sign out</span>
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="mx-auto w-full max-w-6xl px-5 pt-6 sm:px-8">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div className="flex items-center gap-3">
              <button
                type="button"
                aria-label="Toggle navigation"
                onClick={() => setMobileOpen(true)}
                className="rounded-lg border border-slate-300 bg-white p-2 text-slate-700 lg:hidden dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
              >
                <Menu className="h-4 w-4" />
              </button>
              <div id="page-header-slot" />
            </div>

            <div className="flex items-center gap-3">
              <div className="relative flex-1 sm:w-64">
                <Search className="pointer-events-none absolute top-2.5 left-3.5 h-4 w-4 text-slate-400" />
                <input
                  value={searchQuery ?? ""}
                  onChange={(e) => onSearchChange?.(e.target.value)}
                  placeholder="Search accounts, goals, documents"
                  className="w-full rounded-full border border-slate-200 bg-white py-2 pr-4 pl-9 text-sm text-slate-800 placeholder:text-slate-400 outline-none focus:border-[#5B4CE6] dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                />
              </div>
              <button
                type="button"
                onClick={() => onNavigate("messages")}
                className="shrink-0 rounded-full bg-[#5B4CE6] px-5 py-2 text-sm font-medium text-white shadow-xs transition hover:bg-[#4b3cd4]"
              >
                Message advisor
              </button>
            </div>
          </div>
        </div>

        <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-6 sm:px-8">{children}</main>
      </div>
    </div>
  );
}
