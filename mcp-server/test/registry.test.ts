import { describe, expect, it } from "vitest";
import { getHolders, getSecurity, normalizeTicker, RegistryError, type Queryable } from "../src/registry.js";

function fakeDb(rows: unknown[]): Queryable & { calls: { text: string; params?: unknown[] }[] } {
  const calls: { text: string; params?: unknown[] }[] = [];
  return {
    calls,
    async query<T>(text: string, params?: unknown[]) {
      calls.push({ text, params });
      return { rows: rows as T[] };
    },
  };
}

describe("normalizeTicker", () => {
  it("upper-cases and trims", () => {
    expect(normalizeTicker(" mapl ")).toBe("MAPL");
  });

  it.each(["", "MAPL1", "TOOLONGX", "MA PL", "'; DROP TABLE holders;--"])(
    "rejects invalid ticker %j",
    (bad) => {
      expect(() => normalizeTicker(bad)).toThrow(RegistryError);
    },
  );
});

describe("getSecurity", () => {
  it("passes the ticker as a bound parameter", async () => {
    const db = fakeDb([{ ticker: "MAPL", issuer_name: "Maple", currency: "CAD" }]);
    const sec = await getSecurity(db, "mapl");
    expect(sec?.ticker).toBe("MAPL");
    expect(db.calls[0].params).toEqual(["MAPL"]);
  });

  it("returns null when the ticker is unknown", async () => {
    expect(await getSecurity(fakeDb([]), "ZZZZ")).toBeNull();
  });
});

describe("getHolders", () => {
  it("converts share counts to numbers", async () => {
    const db = fakeDb([{ holder_id: 1, name: "A", province: "ON", shares: "150" }]);
    const holders = await getHolders(db, "MAPL", "2027-01-15");
    expect(holders[0].shares).toBe(150);
    expect(db.calls[0].params).toEqual(["MAPL", "2027-01-15"]);
  });

  it.each(["2027/01/15", "15-01-2027", "2027-13-45", ""])("rejects bad record date %j", async (bad) => {
    await expect(getHolders(fakeDb([]), "MAPL", bad)).rejects.toThrow(RegistryError);
  });
});
