import { NextResponse } from "next/server";
import { promises as fs } from "fs";
import path from "path";
import { prisma } from "@/lib/db";

type AgentTxLog = {
  x402_payments?: Array<{
    timestamp?: string;
    tx_hash?: string;
    amount_usdc?: number;
    recipient_wallet?: string;
    node_id?: string;
    node_name?: string;
    data_type?: string;
    status?: string;
  }>;
  swaps?: Array<{
    timestamp?: string;
    tx_hash?: string;
    token_in?: string;
    token_out?: string;
    amount_in?: number;
    amount_out?: number;
    price_impact?: number | null;
    status?: string;
  }>;
};

function parseDate(input?: string): Date | undefined {
  if (!input) return undefined;
  const date = new Date(input);
  if (Number.isNaN(date.getTime())) return undefined;
  return date;
}

function normalizeStatus(status?: string): "PENDING" | "CONFIRMED" | "FAILED" {
  const value = (status || "PENDING").toUpperCase();
  if (value === "CONFIRMED" || value === "FAILED" || value === "PENDING") return value;
  return "PENDING";
}

export async function POST() {
  try {
    const db = prisma as any;
    const txLogPath = process.env.AGENT_TX_LOG_PATH || path.resolve(process.cwd(), "../agent/transaction_log.json");

    const raw = await fs.readFile(txLogPath, "utf8");
    const parsed = JSON.parse(raw) as AgentTxLog;

    const x402 = parsed.x402_payments || [];
    const swaps = parsed.swaps || [];

    let imported = 0;
    let skipped = 0;

    for (const p of x402) {
      const txHash = String(p.tx_hash || "").trim().toLowerCase();
      if (!txHash.startsWith("0x")) {
        skipped += 1;
        continue;
      }
      const status = normalizeStatus(p.status);
      const createdAt = parseDate(p.timestamp);

      await db.transaction.upsert({
        where: { txHash },
        update: {
          txType: "X402_PAYMENT",
          status,
          tokenIn: "USDC",
          amountIn: p.amount_usdc != null ? Number(p.amount_usdc) : null,
          toAddress: p.recipient_wallet ?? null,
          nodeId: p.node_id ?? null,
          nodeName: p.node_name ?? null,
          dataType: p.data_type ?? null,
          confirmedAt: status === "CONFIRMED" ? createdAt || new Date() : null,
          metadata: JSON.stringify({ source: "agent.transaction_log.json", kind: "x402_payment" }),
        },
        create: {
          txHash,
          txType: "X402_PAYMENT",
          status,
          tokenIn: "USDC",
          amountIn: p.amount_usdc != null ? Number(p.amount_usdc) : null,
          toAddress: p.recipient_wallet ?? null,
          nodeId: p.node_id ?? null,
          nodeName: p.node_name ?? null,
          dataType: p.data_type ?? null,
          createdAt,
          confirmedAt: status === "CONFIRMED" ? createdAt || new Date() : null,
          metadata: JSON.stringify({ source: "agent.transaction_log.json", kind: "x402_payment" }),
        },
      });

      imported += 1;
    }

    for (const s of swaps) {
      const txHash = String(s.tx_hash || "").trim().toLowerCase();
      if (!txHash.startsWith("0x")) {
        skipped += 1;
        continue;
      }

      const status = normalizeStatus(s.status);
      const createdAt = parseDate(s.timestamp);

      await db.transaction.upsert({
        where: { txHash },
        update: {
          txType: "SWAP",
          status,
          tokenIn: s.token_in ?? null,
          tokenOut: s.token_out ?? null,
          amountIn: s.amount_in != null ? Number(s.amount_in) : null,
          amountOut: s.amount_out != null ? Number(s.amount_out) : null,
          priceImpact: s.price_impact != null ? Number(s.price_impact) : null,
          confirmedAt: status === "CONFIRMED" ? createdAt || new Date() : null,
          metadata: JSON.stringify({ source: "agent.transaction_log.json", kind: "swap" }),
        },
        create: {
          txHash,
          txType: "SWAP",
          status,
          tokenIn: s.token_in ?? null,
          tokenOut: s.token_out ?? null,
          amountIn: s.amount_in != null ? Number(s.amount_in) : null,
          amountOut: s.amount_out != null ? Number(s.amount_out) : null,
          priceImpact: s.price_impact != null ? Number(s.price_impact) : null,
          createdAt,
          confirmedAt: status === "CONFIRMED" ? createdAt || new Date() : null,
          metadata: JSON.stringify({ source: "agent.transaction_log.json", kind: "swap" }),
        },
      });

      imported += 1;
    }

    return NextResponse.json({
      ok: true,
      txLogPath,
      imported,
      skipped,
      sourceCounts: {
        x402: x402.length,
        swaps: swaps.length,
      },
    });
  } catch (error: any) {
    console.error("Failed to import agent transaction log:", error);
    return NextResponse.json(
      { error: "Failed to import agent transaction log", details: error?.message || String(error) },
      { status: 500 },
    );
  }
}

export async function GET() {
  const txLogPath = process.env.AGENT_TX_LOG_PATH || path.resolve(process.cwd(), "../agent/transaction_log.json");
  return NextResponse.json({
    endpoint: "/api/transactions/import-agent-log",
    method: "POST",
    readsFrom: txLogPath,
    note: "Imports agent/transaction_log.json into Transaction table using txHash upserts.",
  });
}
