import { describe, expect, it } from "vitest";
import { carry, isZero, normalize, parseDuration, parseParts, split } from "../duration";

describe("parseDuration — saisie guidée", () => {
  it.each([
    ["1h30", "0130"], ["1 h 30", "0130"], ["1:30", "0130"], ["01 30", "0130"], ["0130", "0130"],
    ["130", "0130"], ["2h", "0200"], ["12h05min", "1205"], ["0000", "0000"], ["45 min", "0045"], [" 0940 ", "0940"],
  ])("%s → %s", (input, hhmm) => {
    const p = parseDuration(input);
    expect(p.kind).toBe("ok");
    if (p.kind === "ok") expect(p.hhmm).toBe(hhmm);
  });

  it.each([["90"], ["45"], ["2"]])("« %s » est ambigu : jamais deviné", (input) => {
    const p = parseDuration(input);
    expect(p.kind).toBe("ambiguous");
    if (p.kind === "ambiguous") expect(p.candidates.length).toBe(2);
  });

  it("« 90 » propose 01h30 (minutes) et 90h00 (heures)", () => {
    const p = parseDuration("90");
    expect(p.kind === "ambiguous" && p.candidates.map((c) => c.hhmm)).toEqual(["0130", "9000"]);
  });

  it("« 120 min » est une conversion à confirmer", () => {
    const p = parseDuration("120 min");
    expect(p.kind === "ambiguous" && p.candidates.map((c) => c.hhmm)).toEqual(["0200"]);
  });

  it("minutes ≥ 60 : erreur + proposition, sans report silencieux", () => {
    const p = parseDuration("1h75");
    expect(p.kind).toBe("minutes_overflow");
    if (p.kind === "minutes_overflow") { expect(p.hhmm).toBe("0175"); expect(p.proposal).toBe("0215"); }
    const q = parseDuration("0175");
    expect(q.kind === "minutes_overflow" && q.proposal).toBe("0215");
  });

  it.each([["abc"], ["1h30x"], ["12345"], ["-130"], ["1,5"]])("« %s » est rejeté", (input) => {
    expect(parseDuration(input).kind).toBe("invalid");
  });

  it("vide", () => expect(parseDuration("   ").kind).toBe("empty"));
});

describe("parseParts — champs HH et MM", () => {
  it("valeurs valides et limites", () => {
    expect(parseParts("1", "30")).toMatchObject({ kind: "ok", hhmm: "0130" });
    expect(parseParts("99", "59")).toMatchObject({ kind: "ok", hhmm: "9959" });
    expect(parseParts("", "45")).toMatchObject({ kind: "ok", hhmm: "0045" });
    expect(parseParts("00", "60")).toMatchObject({ kind: "minutes_overflow", hhmm: "0060", proposal: "0100" });
    expect(parseParts("00", "75")).toMatchObject({ kind: "minutes_overflow", proposal: "0115" });
    expect(parseParts("99", "60").kind).toBe("invalid");        // 100 h : non représentable
    expect(parseParts("a", "10").kind).toBe("invalid");
    expect(parseParts("", "").kind).toBe("empty");
  });
  it("durée nulle signalée", () => expect(isZero(parseParts("00", "00"))).toBe(true));
});

describe("normaliseur", () => {
  it("normalize ne reporte jamais", () => {
    expect(normalize(1, 75)).toBe("0175");
    expect(normalize(100, 0)).toBeNull();
    expect(normalize(-1, 0)).toBeNull();
  });
  it("carry est une proposition", () => {
    expect(carry(1, 75)).toBe("0215");
    expect(carry(99, 60)).toBeNull();
  });
  it("split conserve la valeur", () => {
    expect(split("0130")).toEqual({ hh: "01", mm: "30" });
    expect(split("130")).toEqual({ hh: "1", mm: "30" });
    expect(split("")).toEqual({ hh: "", mm: "" });
  });
});
