import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AppShell } from "./components/layout/AppShell";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  NoPermissionState,
  StaleDataBanner,
} from "./components/states/StandardStates";
import { ApprovalsScreen } from "./features/approvals/ApprovalsScreen";
import { NetWorthTimeline } from "./features/dashboards/NetWorthTimeline";
import type { UserMe } from "./api/client";

const mockUser: UserMe = {
  user_id: "20000000-0000-0000-0000-000000000001",
  firm_id: "10000000-0000-0000-0000-000000000001",
  email: "client@alpha.test",
  full_name: "Elena Vance",
  active_user_group: "individual",
  available_user_groups: ["individual", "institutional"],
  roles: ["client_primary", "plan_sponsor_admin"],
  mfa_verified: true,
};

describe("Phase 0B UI Shell & Standard States", () => {
  it("renders all 5 standard states", () => {
    render(
      <div>
        <LoadingState label="Loading..." />
        <EmptyState title="Nothing here" description="Empty desc" />
        <ErrorState message="Failed to load" />
        <StaleDataBanner asOf="2026-12-23" />
        <NoPermissionState resource="tax lots" />
      </div>,
    );
    expect(screen.getByText("Loading...")).toBeInTheDocument();
    expect(screen.getByText("Nothing here")).toBeInTheDocument();
    expect(screen.getByText("Failed to load")).toBeInTheDocument();
    expect(screen.getByText(/Data may be delayed/)).toBeInTheDocument();
    expect(screen.getByText("Access Restricted")).toBeInTheDocument();
  });

  it("renders workspace switcher for multi-role user", () => {
    render(
      <AppShell
        user={mockUser}
        route="home"
        onNavigate={vi.fn()}
        onSwitchWorkspace={vi.fn()}
        onLogout={vi.fn()}
      >
        <div>Body</div>
      </AppShell>,
    );
    expect(screen.getByLabelText("Switch workspace")).toBeInTheDocument();
    expect(screen.getByText("Wealth dashboard")).toBeInTheDocument();
  });

  it("disables self-approval on own request", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => [
          {
            id: "appr-1",
            firm_id: mockUser.firm_id,
            workflow_type: "trade",
            target_type: "order",
            target_id: "ord-1",
            household_id: null,
            plan_id: null,
            requester_id: mockUser.user_id,
            required_steps: 1,
            status: "pending",
            payload_snapshot: { summary: "Own Trade Request" },
            created_at: "2026-12-23T12:00:00Z",
          },
        ],
      }),
    );

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <ApprovalsScreen user={mockUser} />
      </QueryClientProvider>,
    );

    const btn = await screen.findByRole("button", { name: "Self-Approval Blocked" });
    expect(btn).toBeDisabled();
    vi.unstubAllGlobals();
  });

  it("renders NetWorthTimeline and switches to table alternative", () => {
    render(
      <NetWorthTimeline
        points={[
          {
            as_of_date: "2026-12-23",
            assets_total: "1630000.0000",
            liabilities_total: "-424850.0000",
            net_worth: "1205150.0000",
          },
        ]}
        selectedIndex={0}
        onSelectIndex={vi.fn()}
      />,
    );
    expect(screen.getByText("$1,205,150")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Table Alternative" })).toBeInTheDocument();
  });
});
