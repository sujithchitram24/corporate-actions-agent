#!/usr/bin/env node
// MCP server (stdio) exposing the shareholder registry as tools for AI agents.
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import pg from "pg";
import { z } from "zod";
import { getHolders, getSecurity, listSecurities, RegistryError } from "./registry.js";

const pool = new pg.Pool({
  connectionString: process.env.DATABASE_URL ?? "postgresql://localhost/corporate_actions",
  max: 4,
});

const server = new McpServer({ name: "shareholder-registry", version: "1.0.0" });

function ok(data: unknown) {
  return { content: [{ type: "text" as const, text: JSON.stringify(data) }] };
}

function fail(err: unknown) {
  // Registry errors are expected (bad input); anything else is reported without internals.
  const message = err instanceof RegistryError ? err.message : "Registry lookup failed";
  if (!(err instanceof RegistryError)) console.error(err);
  return { isError: true, content: [{ type: "text" as const, text: message }] };
}

server.registerTool(
  "list_securities",
  {
    title: "List securities",
    description: "List every security in the registry (ticker, issuer name, currency).",
    inputSchema: {},
    annotations: { readOnlyHint: true },
  },
  async () => {
    try {
      return ok(await listSecurities(pool));
    } catch (err) {
      return fail(err);
    }
  },
);

server.registerTool(
  "get_security",
  {
    title: "Get security",
    description: "Look up one security by ticker. Returns null if the ticker is not in the registry.",
    inputSchema: { ticker: z.string().describe("Ticker symbol, e.g. MAPL") },
    annotations: { readOnlyHint: true },
  },
  async ({ ticker }) => {
    try {
      return ok(await getSecurity(pool, ticker));
    } catch (err) {
      return fail(err);
    }
  },
);

server.registerTool(
  "get_holders",
  {
    title: "Get holders of record",
    description:
      "List holders of record for a security on a record date (YYYY-MM-DD), with shares held.",
    inputSchema: {
      ticker: z.string().describe("Ticker symbol, e.g. MAPL"),
      record_date: z.string().describe("Record date, YYYY-MM-DD"),
    },
    annotations: { readOnlyHint: true },
  },
  async ({ ticker, record_date }) => {
    try {
      return ok(await getHolders(pool, ticker, record_date));
    } catch (err) {
      return fail(err);
    }
  },
);

const transport = new StdioServerTransport();
await server.connect(transport);
console.error("shareholder-registry MCP server running on stdio");

const shutdown = async () => {
  await server.close();
  await pool.end();
  process.exit(0);
};
process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
