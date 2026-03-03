import { NextResponse } from "next/server";
import { prisma } from "@/lib/db";
import { ethers } from "ethers";

// ERC20 ABI for balanceOf
const ERC20_ABI = [
  "function balanceOf(address owner) view returns (uint256)",
  "function decimals() view returns (uint8)",
];

async function getWalletBalances() {
  try {
    const rpcUrl = process.env.RPC_URL || "https://rpc.cc3-testnet.creditcoin.network";
    const walletPrivateKey = process.env.WALLET_PRIVATE_KEY;
    const wctcContractAddress = process.env.WCTC_CONTRACT;
    const usdcContractAddress = process.env.USDC_CONTRACT;

    if (!walletPrivateKey || !wctcContractAddress || !usdcContractAddress) {
      console.warn("Missing blockchain config, falling back to DB snapshot");
      return null;
    }

    // Create provider and signer
    const provider = new ethers.JsonRpcProvider(rpcUrl);
    const signer = new ethers.Wallet(walletPrivateKey, provider);
    const walletAddress = signer.address;

    // Create contract instances
    const wctcContract = new ethers.Contract(wctcContractAddress, ERC20_ABI, provider);
    const usdcContract = new ethers.Contract(usdcContractAddress, ERC20_ABI, provider);

    // Fetch balances and decimals in parallel
    const [wctcBalanceRaw, usdcBalanceRaw, wctcDecimals, usdcDecimals] = await Promise.all([
      wctcContract.balanceOf(walletAddress),
      usdcContract.balanceOf(walletAddress),
      wctcContract.decimals(),
      usdcContract.decimals(),
    ]);

    // Convert from wei/base units to human-readable
    const wctcBalance = parseFloat(ethers.formatUnits(wctcBalanceRaw, wctcDecimals));
    const usdcBalance = parseFloat(ethers.formatUnits(usdcBalanceRaw, usdcDecimals));

    return {
      wctcBalance,
      usdcBalance,
      walletAddress,
    };
  } catch (error) {
    console.error("Error fetching blockchain balances:", error);
    return null;
  }
}

export async function GET(req: Request) {
  try {
    const db = prisma as any;
    // Extract wallet address from query params (if provided)
    const { searchParams } = new URL(req.url);
    const walletAddress = searchParams.get('walletAddress');

    // 1. Fetch Aggregates
    const tradeStats = await prisma.trade.aggregate({
      _count: {
        id: true,
        _all: true, // Total trades
      },
      _sum: {
        realizedPnL: true, // Total P&L
      },
      _avg: {
        confidence: true, // Avg Confidence
      },
    });

    // 2. Count Wins specifically
    const winCount = await prisma.trade.count({
      where: {
        isWin: true,
      },
    });

    // 3. Count today's x402 purchases / swaps from transaction ledger
    const startOfToday = new Date();
    startOfToday.setUTCHours(0, 0, 0, 0);

    const [alphaCount, swapTxToday, txToday] = await Promise.all([
      db.transaction.count({
        where: {
          txType: 'X402_PAYMENT',
          createdAt: {
            gte: startOfToday,
          },
        },
      }),
      db.transaction.count({
        where: {
          txType: 'SWAP',
          createdAt: {
            gte: startOfToday,
          },
        },
      }),
      db.transaction.count({
        where: {
          createdAt: {
            gte: startOfToday,
          },
        },
      }),
    ]);

    // 4. Calculate Win Rate
    const totalTrades = tradeStats._count._all;
    const winRate = totalTrades > 0 ? (winCount / totalTrades) * 100 : 0;

    // 5. Try to get real balances from blockchain first, fall back to DB snapshot
    let wctcBalance = 0;
    let usdcBalance = 0;
    let currentBalanceUsd = 0;

    const blockchainBalances = await getWalletBalances();
    if (blockchainBalances) {
      wctcBalance = blockchainBalances.wctcBalance;
      usdcBalance = blockchainBalances.usdcBalance;
      // Estimate USD value (simple: USDC is $1, WCTC needs market price)
      // For now, just use USDC as the primary USD value
      currentBalanceUsd = usdcBalance;
    } else {
      // Fallback to DB snapshot if blockchain fetch fails
      const latestSnapshot = await prisma.portfolioSnapshot.findFirst({
        orderBy: { timestamp: "desc" },
      });
      wctcBalance = latestSnapshot?.wctcBalance || 0;
      usdcBalance = latestSnapshot?.usdcBalance || 0;
      currentBalanceUsd = latestSnapshot?.totalValueUsd || 0;
    }

    // 6. Calculate Percentage Growth (Simple Estimate)
    // (Total PnL / (Current Balance - Total PnL)) * 100
    const totalPnL = tradeStats._sum.realizedPnL || 0;
    const startingCapital = currentBalanceUsd - totalPnL;
    
    let profitPercent = 0;
    if (startingCapital > 0) {
      profitPercent = (totalPnL / startingCapital) * 100;
    }

    return NextResponse.json({
      wctcBalance,
      usdcBalance,
      walletBalanceUsd: currentBalanceUsd,
      alphaPurchased: alphaCount,
      swapTxToday,
      txToday,
      totalPnL: totalPnL,
      profitPercent: profitPercent,
      winRate: winRate,
      totalTrades: totalTrades,
      avgConfidence: (tradeStats._avg.confidence || 0) * 100, // Convert 0.85 to 85.0
    });

  } catch (error) {
    console.error("Stats API Error:", error);
    return NextResponse.json({ error: "Failed to fetch stats" }, { status: 500 });
  }
}