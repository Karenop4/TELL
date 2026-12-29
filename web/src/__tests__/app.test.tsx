import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import manifestJson from "../../public/data/synthetic/manifest.json";
import alphaJson from "../../public/data/synthetic/teams/syn_rival_alpha.json";
import c9Json from "../../public/data/synthetic/teams/syn_cloud9.json";
import c9gcJson from "../../public/data/synthetic/teams/syn_cloud9_gc.json";
import { App } from "../App";
import { toggleRoundCondition } from "../components/RoundSituationFilter";
import { parseManifest } from "../contracts/types";

const SYNTHETIC_FILES: Record<string, unknown> = {
  "manifest.json": manifestJson,
  "teams/syn_rival_alpha.json": alphaJson,
  "teams/syn_cloud9.json": c9Json,
  "teams/syn_cloud9_gc.json": c9gcJson,
};

function requestUrl(input: string | URL | Request): string {
  if (typeof input === "string") {
    return input;
  }
  return input instanceof URL ? input.href : input.url;
}

function mockFetchFromSynthetic() {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
    const url = requestUrl(input);
    if (!url.startsWith("/data/synthetic/")) {
      return Promise.resolve(new Response("Not Found", { status: 404 }));
    }
    const rel = url.replace("/data/synthetic/", "");
    const payload = SYNTHETIC_FILES[rel];
    if (!payload) {
      return Promise.resolve(new Response("Not Found", { status: 404 }));
    }
    return Promise.resolve(
      new Response(JSON.stringify(payload), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
  });
}

describe("TELL Web App — Coach Flows & Security", () => {
  beforeEach(() => {
    mockFetchFromSynthetic();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders Opponent tells from synthetic manifest, caps at <= 5, and opens Evidence map", async () => {
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/Synthetic Demo Dataset/i)).toBeInTheDocument();
    });
    // Aggregate button stays hidden when /data/aggregate/manifest.json returns 404 (public Pages)
    expect(screen.queryByRole("button", { name: "Aggregate" })).not.toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText(/After losing the previous round/i)).toBeInTheDocument();
    });

    const cards = screen.getAllByRole("article");
    expect(cards.length).toBeGreaterThan(0);
    expect(cards.length).toBeLessThanOrEqual(5);

    // Open Evidence modal popup for the first Tell card without leaving Opponent
    const inspectButtons = screen.getAllByRole("button", { name: /Inspect Evidence/i });
    const firstBtn = inspectButtons[0];
    expect(firstBtn).toBeDefined();
    if (firstBtn) {
      fireEvent.click(firstBtn);
    }

    await waitFor(() => {
      expect(screen.getByRole("dialog")).toBeInTheDocument();
      expect(screen.getByRole("img", { name: /coordinate plot/i })).toBeInTheDocument();
    });
    expect(screen.getByText(/SYN-1001/)).toBeInTheDocument();
    expect(screen.getByText(/SYN-1005/)).toBeInTheDocument();

    // Pressing Escape closes the modal while keeping Opponent cards mounted
    fireEvent.keyDown(window, { key: "Escape" });
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
    expect(screen.getByText(/Actionable Calls/i)).toBeInTheDocument();
  });

  it("navigates to Mirror (Cloud9 & Cloud9 GC) and Method with explicit cast-position disclaimer", async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/Synthetic Demo Dataset/i)).toBeInTheDocument();
    });
    // Aggregate button stays hidden when /data/aggregate/manifest.json returns 404 (public Pages)
    expect(screen.queryByRole("button", { name: "Aggregate" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Mirror" }));
    await waitFor(() => {
      expect(screen.getByText(/Mirror — Cloud9 & Cloud9 GC/i)).toBeInTheDocument();
    });
    await waitFor(() => {
      expect(screen.getByText(/Cast position only/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Method" }));
    expect(screen.getByText(/Method & Limitations/i)).toBeInTheDocument();
    expect(screen.getByText(/Ability cast position is not landing position/i)).toBeInTheDocument();
  });

  it("rejects unsafe data_file paths in manifest validation", () => {
    const teams = manifestJson.teams.map((t, i) =>
      i === 0 ? { ...t, data_file: "../secret.json" } : t,
    );
    expect(() => parseManifest({ ...manifestJson, teams })).toThrow(/Unsafe data_file/);
  });

  it("populates tells when switching maps and sides across Opponent and Mirror", async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/After losing the previous round/i)).toBeInTheDocument();
    });

    const mapSelect = screen.getByLabelText("Map");
    fireEvent.change(mapSelect, { target: { value: "ascent" } });
    await waitFor(() => {
      expect(screen.getByText(/Early utility cast from West half/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Defense" }));
    await waitFor(() => {
      expect(screen.getByText(/Round immediately after losing an Operator/i)).toBeInTheDocument();
    });
  });

  it("disables inapplicable Round State chips and filters active Tells cleanly", async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/After losing the previous round/i)).toBeInTheDocument();
    });

    // Conditions without any Tell on Lotus Attack must be disabled
    expect(screen.getByRole("button", { name: /Won prev round/i })).toBeDisabled();

    // Activate enabled condition "Lost prev round" — surfaces matching Tell with "Triggers now"
    fireEvent.click(screen.getByRole("button", { name: /Lost prev round/i }));
    expect(screen.getByText(/LIVE CALL: 1 verified Tell triggers/i)).toBeInTheDocument();
    expect(screen.getByText(/Triggers now/i)).toBeInTheDocument();
    expect(screen.getAllByRole("article")).toHaveLength(1);

    // Reset restores all 3 cards on Lotus Attack
    fireEvent.click(screen.getByRole("button", { name: /Reset \(1\)/i }));
    expect(screen.getAllByRole("article")).toHaveLength(3);

    // Pure helper resolves mutually exclusive condition pairs
    const afterWin = toggleRoundCondition(["prev_round_lost"], "prev_round_won");
    expect(afterWin).toEqual(["prev_round_won"]);
  });

  it("opens and closes the floating Coach Glossary popup with terms and symbols", async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/Synthetic Demo Dataset/i)).toBeInTheDocument();
    });
    // Aggregate button stays hidden when /data/aggregate/manifest.json returns 404 (public Pages)
    expect(screen.queryByRole("button", { name: "Aggregate" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Open coach glossary/i }));
    expect(screen.getByRole("dialog", { name: /Quick Coach Glossary/i })).toBeInTheDocument();
    expect(screen.getByText(/Treat as noise and ignore/i)).toBeInTheDocument();

    fireEvent.keyDown(window, { key: "Escape" });
    await waitFor(() => {
      expect(
        screen.queryByRole("dialog", { name: /Quick Coach Glossary/i }),
      ).not.toBeInTheDocument();
    });
  });

  it("renders HTML/script characters in team names as escaped plain text", async () => {
    vi.restoreAllMocks();
    const xssName = "<script>alert(1)</script>";
    const teams = manifestJson.teams.map((t, i) => (i === 0 ? { ...t, display_name: xssName } : t));
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = requestUrl(input);
      if (url.endsWith("manifest.json")) {
        return Promise.resolve(
          new Response(JSON.stringify({ ...manifestJson, teams }), { status: 200 }),
        );
      }
      const rel = url.replace("/data/synthetic/", "");
      const payload = SYNTHETIC_FILES[rel];
      return Promise.resolve(new Response(JSON.stringify(payload), { status: 200 }));
    });

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/<script>alert\(1\)<\/script>/)).toBeInTheDocument();
    });
    expect(document.querySelector("script")).toBeNull();
  });
});
