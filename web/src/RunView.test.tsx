import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { Run } from "./api";
import RunView from "./RunView";

function makeRun(overrides: Partial<Run> = {}): Run {
  return {
    run_id: "r1",
    status: "awaiting_approval",
    notice: { action_type: "cash_dividend", ticker: "MAPL", amount_per_share: "0.425", new_name: null },
    security: { ticker: "MAPL", issuer_name: "Maple Leaf Rail Corp.", currency: "CAD" },
    summary: { holders: 2, total_shares: 433, total_cash: "184.03", total_new_shares: 0, fractional_holders: 0 },
    entitlements: [
      { holder_id: 1, name: "A", shares_held: 100, cash_amount: "42.50", new_shares: null, fractional_shares: "0", flags: [] },
      { holder_id: 2, name: "B", shares_held: 333, cash_amount: "141.53", new_shares: null, fractional_shares: "0", flags: [] },
    ],
    problems: [],
    steps: ["parse_notice", "lookup_registry", "self_check"],
    parse_attempts: 1,
    reviewer: null,
    review_comment: null,
    communication: null,
    ...overrides,
  };
}

describe("RunView", () => {
  it("keeps approve and reject disabled until a reviewer name is entered", async () => {
    render(<RunView run={makeRun()} onDecide={vi.fn()} />);
    const approve = screen.getByRole("button", { name: "Approve" });
    expect(approve).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Reviewer name"), "Sujith");
    expect(approve).toBeEnabled();
  });

  it("sends the decision with trimmed reviewer and comment", async () => {
    const onDecide = vi.fn().mockResolvedValue(undefined);
    render(<RunView run={makeRun()} onDecide={onDecide} />);
    await userEvent.type(screen.getByLabelText("Reviewer name"), "  ops  ");
    await userEvent.type(screen.getByLabelText("Comment (optional)"), "wrong ratio");
    await userEvent.click(screen.getByRole("button", { name: "Reject" }));
    expect(onDecide).toHaveBeenCalledWith(false, "ops", "wrong ratio");
  });

  it("shows self-check problems as an alert", () => {
    render(<RunView run={makeRun({ problems: ["Issuer does not match registry"] })} onDecide={vi.fn()} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Issuer does not match registry");
  });

  it("hides null fields and shows the summary", () => {
    render(<RunView run={makeRun()} onDecide={vi.fn()} />);
    expect(screen.queryByText("new name")).not.toBeInTheDocument();
    expect(screen.getByTestId("summary")).toHaveTextContent("2 holders");
    expect(screen.getByTestId("summary")).toHaveTextContent("184.03");
  });

  it("has no review form once a run is decided, and shows the draft", () => {
    render(<RunView run={makeRun({ status: "approved", communication: "Notice to holders" })} onDecide={vi.fn()} />);
    expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
    expect(screen.getByTestId("communication")).toHaveTextContent("Notice to holders");
  });

  it("labels runs that need manual review", () => {
    render(<RunView run={makeRun({ status: "needs_review", entitlements: [], summary: null })} onDecide={vi.fn()} />);
    expect(screen.getByTestId("status")).toHaveTextContent("Needs manual review");
  });
});
