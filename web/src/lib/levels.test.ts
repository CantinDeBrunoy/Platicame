import { describe, expect, it } from "vitest";
import { formatGrade, gradeBand, weightedAverage } from "./grades";
import { cefrOf, levelBelow, MASTERY_THRESHOLD, nextSubLevel, skillLevel } from "./levels";

describe("règle des 12/20", () => {
  it("donne le niveau visé à partir de 12/20", () => {
    expect(MASTERY_THRESHOLD).toBe(12);
    expect(skillLevel(12.0, "B1.1")).toBe("B1");
    expect(skillLevel(13.5, "B1.2")).toBe("B1");
    expect(skillLevel(20, "C2.2")).toBe("C2");
  });

  it("donne le niveau inférieur sous 12/20", () => {
    expect(skillLevel(11.9, "B1.1")).toBe("A2");
    expect(skillLevel(9.4, "B1")).toBe("A2");
    expect(skillLevel(0, "B2.1")).toBe("B1");
  });

  it("ne descend pas sous A1", () => {
    expect(skillLevel(5, "A1.1")).toBe("A1");
    expect(levelBelow("A1")).toBe("A1");
  });

  it("manipule les sous-niveaux", () => {
    expect(cefrOf("B1.2")).toBe("B1");
    expect(nextSubLevel("B1.1")).toBe("B1.2");
    expect(nextSubLevel("B1.2")).toBe("B2.1");
    expect(nextSubLevel("C2.2")).toBe("C2.2");
  });
});

describe("notes", () => {
  it("classe les notes par bande de couleur", () => {
    expect(gradeBand(7.9)).toBe("low");
    expect(gradeBand(8)).toBe("mid");
    expect(gradeBand(11.9)).toBe("mid");
    expect(gradeBand(12)).toBe("ok");
    expect(gradeBand(16)).toBe("top");
  });

  it("formate à la française", () => {
    expect(formatGrade(13.4)).toBe("13,4");
    expect(formatGrade(12)).toBe("12,0");
  });

  it("calcule la moyenne pondérée des compétences", () => {
    const all = (g: number) =>
      (["listening", "fluency", "grammar", "vocabulary", "pronunciation", "interaction"] as const).map((skill) => ({ skill, grade20: g }));
    expect(weightedAverage(all(12))).toBeCloseTo(12);
    expect(
      weightedAverage([
        { skill: "listening", grade20: 10 },
        { skill: "pronunciation", grade20: 16 },
      ]),
    ).toBeCloseTo(12);
    expect(weightedAverage([])).toBeNull();
  });
});
