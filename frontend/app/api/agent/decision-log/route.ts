import { NextResponse } from 'next/server';
import { prisma } from '@/lib/db';

export async function GET() {
  // Get the 50 most recent TradeDecision entries, joined with trade and dataLog
  const logs = await prisma.tradeDecision.findMany({
    orderBy: { decidedAt: 'desc' },
    take: 50,
    include: {
      trade: true,
      dataLog: true
    }
  });
  const decisionLog = logs
    .map((l) => {
      let parsed: any = null;
      try {
        parsed = l.context ? JSON.parse(l.context) : null;
      } catch {
        parsed = null;
      }

      const action = typeof parsed?.action === 'string' ? parsed.action.trim() : '';
      const amount = typeof parsed?.amount === 'string' ? parsed.amount.trim() : '';
      const isSwapAction = action.includes('->');
      const hasPercent = amount.includes('%');

      if (!isSwapAction || !amount || hasPercent) {
        return null;
      }

      return {
        decidedAt: l.decidedAt,
        action,
        amount,
        context: l.context || ''
      };
    })
    .filter(Boolean);

  return NextResponse.json({ decisionLog });
}

export async function POST(request: Request) {
  // Accepts: tradeId, dataLogId, context, bias, confidence
  const body = await request.json();
  const { tradeId, dataLogId, context, bias, confidence } = body;
  if (!tradeId || !dataLogId) {
    return NextResponse.json({ error: 'tradeId and dataLogId required' }, { status: 400 });
  }
  const decision = await prisma.tradeDecision.create({
    data: {
      tradeId,
      dataLogId,
      context: context || null,
      execution_bias: bias || null,
      risk_confidence: confidence || null
    }
  });
  return NextResponse.json({ success: true, decision });
}
