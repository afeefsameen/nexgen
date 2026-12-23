import { QueryClient, QueryClientProvider, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, UserGroup } from "./api/client";
import { AppShell, NavRoute } from "./components/layout/AppShell";
import { LoadingState } from "./components/states/StandardStates";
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
  const [loginError, setLoginError] = useState<string | null>(null);

  const meQuery = useQuery({
    queryKey: ["auth-me"],
    queryFn: api.getMe,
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
      <div className="flex min-h-screen items-center justify-center bg-[#F3F6F8] p-6">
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
      onNavigate={setRoute}
      onSwitchWorkspace={(g) => switchMut.mutate(g)}
      onLogout={() => logoutMut.mutate()}
    >
      {route === "home" && <DashboardHome user={user} />}
      {route === "documents" && <DocumentsScreen user={user} />}
      {route === "tax" && <TaxEstateScreen />}
      {route === "approvals" && <ApprovalsScreen user={user} />}
      {route === "audit" && <AuditLogScreen />}
      {route === "jobs" && <JobsScreen />}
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
