import { fireEvent, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { renderRoute } from "@/test/utils";
import { CallReport } from "./CallReport";

function renderReport(id: string) {
  vi.stubEnv("VITE_USE_MOCKS", "true");
  return renderRoute(`/bilan/${id}`, "/bilan/:id", <CallReport />);
}

describe("bilan d'appel", () => {
  it("affiche la note, les compétences et le top 3 des erreurs", async () => {
    renderReport("s-2026-12-16");
    expect(await screen.findByText("13,4")).toBeInTheDocument();
    expect(screen.getByText("Top 3 des erreurs")).toBeInTheDocument();
    expect(screen.getByText("Compréhension orale")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Ajouter aux révisions" })).toHaveLength(3);
  });

  it("déplie toutes les erreurs", async () => {
    renderReport("s-2026-12-16");
    fireEvent.click(await screen.findByRole("button", { name: "Voir les 7 erreurs" }));
    expect(screen.getByText("Toutes les erreurs")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Ajouter aux révisions" })).toHaveLength(7);
  });

  it("ajoute une erreur aux révisions", async () => {
    renderReport("s-2026-12-16");
    const [first] = await screen.findAllByRole("button", { name: "Ajouter aux révisions" });
    fireEvent.click(first);
    expect(screen.getByRole("button", { name: "Dans tes révisions" })).toBeInTheDocument();
  });

  it("signale un bilan introuvable", async () => {
    renderReport("inconnue");
    expect(await screen.findByRole("alert")).toBeInTheDocument();
  });
});
