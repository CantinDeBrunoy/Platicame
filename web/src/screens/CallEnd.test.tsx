import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { CUT_OFF_NOTICE } from "@/call/useCall";
import { CallEnd } from "./CallEnd";

describe("écran de fin d'appel", () => {
  it("signale une communication coupée avant d'attendre le bilan", () => {
    vi.stubEnv("VITE_USE_MOCKS", "true");
    render(
      <MemoryRouter initialEntries={[{ pathname: "/appel/fin", state: { sessionId: "s-2026-12-16", simulated: false, kind: "call", reason: CUT_OFF_NOTICE } }]}>
        <Routes>
          <Route path="/appel/fin" element={<CallEnd />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(screen.getByText(CUT_OFF_NOTICE)).toBeInTheDocument();
    expect(screen.getByText("Profe prépare ton bilan…")).toBeInTheDocument();
  });
});
