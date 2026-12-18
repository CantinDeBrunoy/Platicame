// Cohérence linguistique des données de démo : sens des corrections, accord avec l'élève (Camille, une femme).
import { describe, expect, it } from "vitest";
import { CALL_SCRIPT } from "@/call/scripts";
import { DEMO_EXAM, REPORT_16 } from "./data";

describe("données de démo", () => {
  it("chaque erreur du bilan apparaît telle quelle dans la phrase de l'élève qui la porte", () => {
    for (const err of REPORT_16.allErrors) {
      const turn = REPORT_16.transcript.find((t) => t.errorIds.includes(err.id));
      expect(turn, err.id).toBeDefined();
      expect(turn?.text.toLowerCase()).toContain(err.original.toLowerCase());
    }
  });

  it("corrige « pienso de volver » en « pienso volver » et « he ido … ayer » en « fui … ayer »", () => {
    const pairs = REPORT_16.allErrors.map((e) => [e.original, e.correction]);
    expect(pairs).toContainEqual(["pienso de volver", "pienso volver"]);
    expect(pairs).toContainEqual(["he ido al mercado ayer", "fui al mercado ayer"]);
  });

  it("accorde au féminin ce qui parle de l'élève", () => {
    const texts = [...REPORT_16.transcript.map((t) => t.text), ...CALL_SCRIPT.flatMap((s) => ("text" in s ? [s.text] : []))];
    expect(texts.join(" ")).not.toMatch(/\bcansado\b/);
    expect(texts.join(" ")).toMatch(/estás cansada/);
  });

  it("décrit le point faible du passé dans le bon sens", () => {
    expect(DEMO_EXAM.weaknessesFr).toContain("Passé composé au lieu du passé simple (pretérito) pour un moment daté");
  });
});
