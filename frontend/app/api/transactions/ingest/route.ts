import { NextResponse } from "next/server";
import { prisma } from "@/lib/db";

type TxStatus = "PENDING" | "CONFIRMED" | "FAILED";
type TxType = "X402_PAYMENT" | "SWAP";

function normalizeStatus(status?: string): TxStatus {
  const value = (status || "PENDING").toUpperCase();
  if (value === "CONFIRMED" || value === "FAILED" || value === "PENDING") {
    return value;
  }
  return "PENDING";
}

function normalizeType(txType?: string): TxType | null {
  const value = (txType || "").toUpperCase();
  if (value === "X402_PAYMENT" || value === "SWAP") {
    return value;
  }
  return null;
}

function parseDate(input?: string): Date | undefined {
  if (!input) return undefined;
  const date = new Date(input);
  if (Number.isNaN(date.getTime())) return undefined;
  return date;
}

export async function POST(req: Request) {
  try {
    const db = prisma as any;
    const body = await req.json();

    const txHash = String(body?.txHash || "").trim().toLowerCase();
    const txType = normalizeType(body?.txType);

    if (!txHash || !txType) {
      return NextResponse.json(
        {
          error: "Missing or invalid required fields",
          required: {
            txHash: "0x...",
            txType: "X402_PAYMENT | SWAP",
          },
        },
        { status: 400 },
      );
    }

    const status = normalizeStatus(body?.status);
    const createdAt = parseDate(body?.timestamp);
    const confirmedAt = parseDate(body?.confirmedAt) || (status === "CONFIRMED" ? new Date() : undefined);

    const tx = await db.transaction.upsert({
      where: { txHash },
      update: {
        txType,
        status,
        tokenIn: body?.tokenIn ?? null,
        tokenOut: body?.tokenOut ?? null,
        amountIn: body?.amountIn != null ? Number(body.amountIn) : null,
        amountOut: body?.amountOut != null ? Number(body.amountOut) : null,
        amountUsd: body?.amountUsd != null ? Number(body.amountUsd) : null,
        priceImpact: body?.priceImpact != null ? Number(body.priceImpact) : null,
        chainId: body?.chainId != null ? Number(body.chainId) : null,
        network: body?.network ?? null,
        blockNumber: body?.blockNumber != null ? Number(body.blockNumber) : null,
        fromAddress: body?.fromAddress ?? null,
        toAddress: body?.toAddress ?? null,
        nodeId: body?.nodeId ?? null,
        nodeName: body?.nodeName ?? null,
        dataType: body?.dataType ?? null,
        metadata: body?.metadata != null ? JSON.stringify(body.metadata) : null,
        confirmedAt: confirmedAt ?? null,
      },
      create: {
        txHash,
        txType,
        status,
        tokenIn: body?.tokenIn ?? null,
        tokenOut: body?.tokenOut ?? null,
        amountIn: body?.amountIn != null ? Number(body.amountIn) : null,
        amountOut: body?.amountOut != null ? Number(body.amountOut) : null,
        amountUsd: body?.amountUsd != null ? Number(body.amountUsd) : null,
        priceImpact: body?.priceImpact != null ? Number(body.priceImpact) : null,
        chainId: body?.chainId != null ? Number(body.chainId) : null,
        network: body?.network ?? null,
        blockNumber: body?.blockNumber != null ? Number(body.blockNumber) : null,
        fromAddress: body?.fromAddress ?? null,
        toAddress: body?.toAddress ?? null,
        nodeId: body?.nodeId ?? null,
        nodeName: body?.nodeName ?? null,
        dataType: body?.dataType ?? null,
        metadata: body?.metadata != null ? JSON.stringify(body.metadata) : null,
        createdAt,
        confirmedAt: confirmedAt ?? null,
      },
    });

    return NextResponse.json({ ok: true, transaction: tx });
  } catch (error: any) {
    console.error("Transaction ingest failed:", error);
    return NextResponse.json(
      { error: "Failed to ingest transaction", details: error?.message || String(error) },
      { status: 500 },
    );
  }
}

export async function GET() {
  return NextResponse.json({
    endpoint: "/api/transactions/ingest",
    method: "POST",
    required: ["txHash", "txType"],
    txType: ["X402_PAYMENT", "SWAP"],
    status: ["PENDING", "CONFIRMED", "FAILED"],
  });
}
