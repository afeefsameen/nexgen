import { QueryClient, QueryClientProvider, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, UserGroup } from "./api/client";
import { AppShell, NavRoute } from "./components/layout/AppShell";
import { EmptyState, LoadingState } from "./components/states/StandardStates";
import { ApprovalsScreen } from "./features/approvals/ApprovalsScreen";
import { AuditLogScreen } from "./features/audit/AuditLogScreen";
import { SignInScreen } from "./features/auth/SignInScreen";
import { DashboardHome } from "./features/dashboards/DashboardHome";
import { DocumentsScreen } from "./features/documents/DocumentsScreen";
import { JobsScreen } from "./features/jobs/JobsScreen";
import { TaxEstateScreen } from "./features/tax/TaxEstateScreen";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: false, refetchOnWindowFocus: false },
  },
});

export function PortalApp() {
  const qc = useQueryClient();
  const [route, setRoute] = useState<NavRoute>("home");
  const [searchQuery, setSearchQuery] = useState("");
  const [loginError, setLoginError] = useState<string | null>(null);

  const meQuery = useQuery({
    queryKey: ["auth-me"],
    queryFn: api.getMe,
  });

  const searchResultsQuery = useQuery({
    queryKey: ["global-search", searchQuery],
    queryFn: () => api.search(searchQuery),
    enabled: Boolean(meQuery.data && searchQuery.trim().length > 0),
  });

  const loginMut = useMutation({
    mutationFn: ({ firm, code }: { firm: string; code: string }) => api.login(firm, code),
    onSuccess: (user) => {
      setLoginError(null);
      qc.setQueryData(["auth-me"], user);
    },
    onError: (err) => setLoginError((err as Error).message),
  });

  const switchMut = useMutation({
    mutationFn: (group: UserGroup) => api.switchWorkspace(group),
    onSuccess: (user) => {
      qc.setQueryData(["auth-me"], user);
      setRoute("home");
    },
  });

  const logoutMut = useMutation({
    mutationFn: api.logout,
    onSuccess: () => {
      qc.clear();
      qc.setQueryData(["auth-me"], null);
    },
  });

  if (meQuery.isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F4F6F5] p-6">
        <div className="w-full max-w-md">
          <LoadingState label="Checking active session..." />
        </div>
      </div>
    );
  }

  const user = meQuery.data;
  if (!user) {
    return (
      <SignInScreen
        onLogin={(firm, code) => loginMut.mutate({ firm, code })}
        error={loginError}
        loading={loginMut.isPending}
      />
    );
  }

  return (
    <AppShell
      user={user}
      route={route}
      onNavigate={(r) => {
        setSearchQuery("");
        setRoute(r);
      }}
      onSwitchWorkspace={(g) => switchMut.mutate(g)}
      onLogout={() => logoutMut.mutate()}
      searchQuery={searchQuery}
      onSearchChange={setSearchQuery}
    >
      {searchQuery.trim().length > 0 ? (
        <div className="space-y-4">
          <h2 className="text-lg font-semibold">Search results for "{searchQuery}"</h2>
          {(searchResultsQuery.data?.length ?? 0) === 0 ? (
            <EmptyState title="No matches" description="Try another keyword across your scope." />
          ) : (
            <div className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
              {searchResultsQuery.data?.map((item) => (
                <div key={`${item.kind}-${item.id}`} className="flex justify-between px-4 py-3 text-sm">
                  <span className="font-medium">{item.title}</span>
                  <span className="text-xs uppercase text-slate-500">
                    {item.kind} • {item.subtitle}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : (
        <>
          {route === "home" && <DashboardHome user={user} onNavigate={setRoute} />}
          {route === "tax" && <TaxEstateScreen />}
          {route === "documents" && <DocumentsScreen user={user} />}
          {route === "approvals" && <ApprovalsScreen user={user} />}
          {route === "audit" && <AuditLogScreen />}
          {route === "jobs" && <JobsScreen />}
          {(route === "retirement" ||
            route === "participant" ||
            route === "advisor" ||
            route === "messages" ||
            route === "reports") && (
            <div className="space-y-4">
              <h1 className="text-2xl font-semibold capitalize">{route} workspace</h1>
              <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
                Connected to live API endpoints for {user.full_name} ({user.active_user_group} role).
              </div>
            </div>
          )}
        </>
      )}
    </AppShell>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <PortalApp />
    </QueryClientProvider>
  );
}
