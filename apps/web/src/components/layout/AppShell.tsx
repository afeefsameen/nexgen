import {
  Activity,
  Briefcase,
  Building2,
  CheckSquare,
  Command,
  FileText,
  FolderLock,
  Home,
  Landmark,
  LogOut,
  Menu,
  Moon,
  ShieldCheck,
  Sun,
  User,
  X,
} from "lucide-react";
import { ReactNode, useEffect, useState } from "react";
import type { UserGroup, UserMe } from "../../api/client";

export type NavRoute = "home" | "documents" | "tax" | "approvals" | "audit" | "jobs";

interface NavItem {
  id: NavRoute;
  label: string;
  icon: typeof Home;
}

const NAV_BY_GROUP: Record<UserGroup, NavItem[]> = {
  individual: [
    { id: "home", label: "Wealth Overview", icon: Home },
    { id: "documents", label: "Document Vault", icon: FolderLock },
    { id: "tax", label: "Tax, Estate & Giving", icon: Landmark },
    { id: "approvals", label: "Requests & Approvals", icon: CheckSquare },
    { id: "audit", label: "Activity Log", icon: FileText },
  ],
  institutional: [
    { id: "home", label: "Plan & Fiduciary Health", icon: Building2 },
    { id: "documents", label: "Plan Documents", icon: FolderLock },
    { id: "approvals", label: "Plan Approvals", icon: CheckSquare },
    { id: "audit", label: "Compliance & Audit", icon: ShieldCheck },
  ],
  internal: [
    { id: "home", label: "Advisor Workstation", icon: Briefcase },
    { id: "documents", label: "Document Vault", icon: FolderLock },
    { id: "tax", label: "Tax & Estate", icon: Landmark },
    { id: "approvals", label: "Approvals Queue", icon: CheckSquare },
    { id: "audit", label: "Audit Trail", icon: ShieldCheck },
    { id: "jobs", label: "Background Jobs", icon: Activity },
  ],
};

export function AppShell({
  user,
  route,
  onNavigate,
  onSwitchWorkspace,
  onLogout,
  children,
}: {
  user: UserMe;
  route: NavRoute;
  onNavigate: (r: NavRoute) => void;
  onSwitchWorkspace: (g: UserGroup) => void;
  onLogout: () => void;
  children: ReactNode;
}) {
  const [dark, setDark] = useState(false);
  const [dense, setDense] = useState(user.active_user_group === "internal");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [cmdOpen, setCmdOpen] = useState(false);
  const [cmdQuery, setCmdQuery] = useState("");

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmdOpen((v) => !v);
      }
      if (e.key === "Escape") {
        setCmdOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const navItems = NAV_BY_GROUP[user.active_user_group] ?? NAV_BY_GROUP.individual;
  const filteredCmd = navItems.filter((n) =>
    n.label.toLowerCase().includes(cmdQuery.trim().toLowerCase()),
  );

  return (
    <div className="min-h-screen bg-[#F3F6F8] text-[#14213D] dark:bg-[#0B1220] dark:text-[#F3F6F8]">
      {/* Top Bar */}
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/95 backdrop-blur dark:border-slate-800 dark:bg-slate-900/95">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              aria-label="Toggle navigation"
              onClick={() => setMobileOpen((v) => !v)}
              className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <div className="flex items-center gap-2">
              <div className="flex h-7 w-7 items-center justify-center rounded-md bg-[#14213D] text-xs font-semibold text-white">
                N
              </div>
              <span className="font-serif text-base font-semibold tracking-tight">
                Nexgile-WealthAgent
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <button
              type="button"
              onClick={() => setCmdOpen(true)}
              className="hidden items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs text-slate-500 hover:border-slate-300 sm:inline-flex dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
            >
              <Command className="h-3.5 w-3.5" />
              <span>Search</span>
              <kbd className="rounded bg-white px-1.5 py-0.5 text-[10px] shadow-xs dark:bg-slate-900">
                Ctrl+K
              </kbd>
            </button>

            {user.available_user_groups.length > 1 && (
              <label className="flex items-center gap-1.5 text-xs">
                <span className="sr-only">Workspace</span>
                <select
                  aria-label="Switch workspace"
                  value={user.active_user_group}
                  onChange={(e) => onSwitchWorkspace(e.target.value as UserGroup)}
                  className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-[#14213D] dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                >
                  {user.available_user_groups.map((g) => (
                    <option key={g} value={g}>
                      {g.charAt(0).toUpperCase() + g.slice(1)}
                    </option>
                  ))}
                </select>
              </label>
            )}

            {user.active_user_group === "internal" && (
              <button
                type="button"
                onClick={() => setDense((d) => !d)}
                className="hidden rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium sm:inline-block dark:border-slate-700"
              >
                {dense ? "Dense: On" : "Dense: Off"}
              </button>
            )}

            <button
              type="button"
              aria-label="Toggle dark mode"
              onClick={() => setDark((d) => !d)}
              className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            <button
              type="button"
              onClick={onLogout}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Sign out</span>
            </button>
          </div>
        </div>
      </header>

      <div className="mx-auto flex max-w-7xl gap-6 px-4 py-6 sm:px-6">
        {/* Sidebar Navigation */}
        <aside
          className={`${
            mobileOpen ? "fixed inset-y-14 left-0 z-20 w-64 bg-white p-4 shadow-lg dark:bg-slate-900" : "hidden"
          } lg:block lg:w-60 lg:shrink-0`}
        >
          <div className="mb-4 rounded-xl border border-slate-200/80 bg-white p-3.5 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-[#0F6E6A]/15 text-[#0F6E6A] dark:text-teal-300">
                <User className="h-4 w-4" />
              </div>
              <div className="min-w-0">
                <p className="truncate text-sm font-medium">{user.full_name}</p>
                <p className="truncate text-xs text-slate-500 capitalize">
                  {user.active_user_group} portal
                </p>
              </div>
            </div>
          </div>

          <nav aria-label="Primary navigation" className="space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = route === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    onNavigate(item.id);
                    setMobileOpen(false);
                  }}
                  className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors ${
                    active
                      ? "bg-[#14213D] text-white dark:bg-[#0F6E6A]"
                      : "text-slate-700 hover:bg-white dark:text-slate-300 dark:hover:bg-slate-800"
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>
        </aside>

        {/* Main Content */}
        <main className={`min-w-0 flex-1 ${dense ? "space-y-4" : "space-y-6"}`}>{children}</main>
      </div>

      {/* Command Palette (Ctrl/Cmd+K) */}
      {cmdOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Command palette"
          className="fixed inset-0 z-50 flex items-start justify-center bg-black/45 pt-24 px-4"
        >
          <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white shadow-2xl dark:border-slate-700 dark:bg-slate-900">
            <div className="flex items-center border-b border-slate-200 px-3 dark:border-slate-800">
              <Command className="h-4 w-4 text-slate-400" />
              <input
                autoFocus
                value={cmdQuery}
                onChange={(e) => setCmdQuery(e.target.value)}
                placeholder="Jump to workspace view..."
                className="w-full bg-transparent px-3 py-3 text-sm outline-none"
              />
              <button
                type="button"
                onClick={() => setCmdOpen(false)}
                className="text-xs text-slate-500 hover:text-slate-800"
              >
                Esc
              </button>
            </div>
            <div className="p-2">
              {filteredCmd.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    onNavigate(item.id);
                    setCmdOpen(false);
                    setCmdQuery("");
                  }}
                  className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  <item.icon className="h-4 w-4 text-[#0F6E6A]" />
                  <span>{item.label}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
