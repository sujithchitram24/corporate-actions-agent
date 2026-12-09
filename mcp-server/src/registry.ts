// Read-only queries against the shareholder registry.
// Kept separate from the MCP wiring so it can be unit-tested with any Queryable.

export interface Queryable {
  query<T>(text: string, params?: unknown[]): Promise<{ rows: T[] }>;
}

export interface Security {
  ticker: string;
  issuer_name: string;
  currency: string;
}

export interface HolderPosition {
  holder_id: number;
  name: string;
  province: string;
  shares: number;
}

const TICKER = /^[A-Z]{1,6}$/;
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

export class RegistryError extends Error {}

export function normalizeTicker(raw: string): string {
  const ticker = raw.trim().toUpperCase();
  if (!TICKER.test(ticker)) {
    throw new RegistryError(`Invalid ticker "${raw}": expected 1-6 letters`);
  }
  return ticker;
}

export async function listSecurities(db: Queryable): Promise<Security[]> {
  const { rows } = await db.query<Security>(
    "SELECT ticker, issuer_name, currency FROM securities ORDER BY ticker",
  );
  return rows;
}

export async function getSecurity(db: Queryable, rawTicker: string): Promise<Security | null> {
  const ticker = normalizeTicker(rawTicker);
  const { rows } = await db.query<Security>(
    "SELECT ticker, issuer_name, currency FROM securities WHERE ticker = $1",
    [ticker],
  );
  return rows[0] ?? null;
}

// Holders of record: each holder's most recent position on or before the record date.
export async function getHolders(
  db: Queryable,
  rawTicker: string,
  recordDate: string,
): Promise<HolderPosition[]> {
  const ticker = normalizeTicker(rawTicker);
  if (!ISO_DATE.test(recordDate) || Number.isNaN(Date.parse(recordDate))) {
    throw new RegistryError(`Invalid record date "${recordDate}": expected YYYY-MM-DD`);
  }
  const { rows } = await db.query<HolderPosition>(
    `SELECT DISTINCT ON (h.id) h.id AS holder_id, h.name, h.province, p.shares
       FROM positions p
       JOIN holders h ON h.id = p.holder_id
       JOIN securities s ON s.id = p.security_id
      WHERE s.ticker = $1 AND p.as_of <= $2::date AND p.shares > 0
      ORDER BY h.id, p.as_of DESC`,
    [ticker, recordDate],
  );
  return rows.map((r) => ({ ...r, shares: Number(r.shares) }));
}
