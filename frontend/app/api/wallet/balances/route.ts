import { NextResponse } from "next/server";
import { ethers } from "ethers";
import dotenv from "dotenv";
import path from "path";
// import { creditcoinTestnet } from "thirdweb/chains"; // Using Creditcoin testnet

// Creditcoin Testnet addresses (replace with actual deployed contract addresses if needed)
const DEFAULT_WCTC_ADDRESS = "0x01f53Ad1fA52e305C7a4461D4c7BAC4EA0a94b2a"; // Example WCTC
const DEFAULT_USDC_ADDRESS = "0x53e0cEd32770115357240e8854023B20638DEF1F"; // Example USDC
const CREDITCOIN_CHAIN_ID = 102031;
const CREDITCOIN_RPC_URL = "https://rpc.cc3-testnet.creditcoin.network";
const ERC20_ABI = [
  "function balanceOf(address account) view returns (uint256)",
  "function decimals() view returns (uint8)",
];

let envLoaded = false;

function ensureEnvLoaded() {
  if (envLoaded) return;
  dotenv.config({ path: path.resolve(process.cwd(), ".env") });
  dotenv.config({ path: path.resolve(process.cwd(), "../.env") });
  dotenv.config({ path: path.resolve(process.cwd(), "../agent/.env") });
  envLoaded = true;
}

function normalizePrivateKey(pk?: string | null): string | null {
  if (!pk) return null;
  const trimmed = pk.trim();
  if (!trimmed) return null;
  return trimmed.startsWith("0x") ? trimmed : `0x${trimmed}`;
}

export async function GET() {
  try {
    ensureEnvLoaded();

    const privateKey = normalizePrivateKey(process.env.WALLET_PRIVATE_KEY);
    if (!privateKey) {
      console.error("[balances API] WALLET_PRIVATE_KEY not set in environment variables");
      return NextResponse.json({ error: "WALLET_PRIVATE_KEY not configured" }, { status: 500 });
    }

    const signer = new ethers.Wallet(privateKey);
    const walletAddress = signer.address;

    // Use Creditcoin Testnet RPC and chainId
    const rpcUrl = CREDITCOIN_RPC_URL;
    const provider = new ethers.JsonRpcProvider(rpcUrl, CREDITCOIN_CHAIN_ID);

    // Use checksummed addresses from ethers.getAddress() for proper EIP55 validation
    const wctcAddress = ethers.getAddress(
      process.env.WCTC_CONTRACT ||
      process.env.WCTC_ADDRESS ||
      process.env.NEXT_PUBLIC_WCTC_ADDRESS ||
      process.env.NEXT_PUBLIC_TEST_WCTC_ADDRESS ||
      DEFAULT_WCTC_ADDRESS
    );
    const usdcAddress = ethers.getAddress(
      process.env.USDC_CONTRACT ||
      process.env.USDC_ADDRESS ||
      process.env.NEXT_PUBLIC_USDC_CONTRACT ||
      DEFAULT_USDC_ADDRESS
    );

    // Debug logs
    console.log("[balances API] rpcUrl:", rpcUrl);
    console.log("[balances API] wctcAddress:", wctcAddress);
    console.log("[balances API] usdcAddress:", usdcAddress);

    // Check if contract code exists at each address
    const [wctcCode, usdcCode] = await Promise.all([
      provider.getCode(wctcAddress),
      provider.getCode(usdcAddress),
    ]);
    if (wctcCode === "0x") {
      console.error(`[balances API] No contract deployed at wctcAddress: ${wctcAddress}`);
      // Return zero balances instead of error to prevent UI from breaking
      return NextResponse.json({
        address: walletAddress,
        wctcBalance: 0,
        usdcBalance: 0,
        tokens: { wctc: wctcAddress, usdc: usdcAddress },
        warning: `No WCTC contract at ${wctcAddress}`,
      });
    }
    if (usdcCode === "0x") {
      console.error(`[balances API] No contract deployed at usdcAddress: ${usdcAddress}`);
      // Return zero balances instead of error to prevent UI from breaking
      return NextResponse.json({
        address: walletAddress,
        wctcBalance: 0,
        usdcBalance: 0,
        tokens: { wctc: wctcAddress, usdc: usdcAddress },
        warning: `No USDC contract at ${usdcAddress}`,
      });
    }

    const wctcContract = new ethers.Contract(wctcAddress, ERC20_ABI, provider);
    const usdcContract = new ethers.Contract(usdcAddress, ERC20_ABI, provider);

    const safeDecimals = async (contract: ethers.Contract, fallback: number) => {
      try {
        return await contract.decimals();
      } catch (err) {
        console.warn(`Failed to get decimals for ${await contract.getAddress()}:`, err);
        return fallback;
      }
    };

    const safeBalance = async (contract: ethers.Contract, address: string) => {
      try {
        return await contract.balanceOf(address);
      } catch (err) {
        console.warn(`Failed to get balance of ${address} for ${await contract.getAddress()}:`, err);
        return BigInt(0);
      }
    };

    const [
      wctcBalanceRaw,
      wctcDecimals,
      usdcBalanceRaw,
      usdcDecimals,
    ] = await Promise.all([
      safeBalance(wctcContract, walletAddress),
      safeDecimals(wctcContract, 18),
      safeBalance(usdcContract, walletAddress),
      safeDecimals(usdcContract, 6),
    ]);

    const wctcBalance = parseFloat(ethers.formatUnits(wctcBalanceRaw, wctcDecimals));
    const usdcBalance = parseFloat(ethers.formatUnits(usdcBalanceRaw, usdcDecimals));

    return NextResponse.json({
      address: walletAddress,
      wctcBalance,
      usdcBalance,
      chainId: CREDITCOIN_CHAIN_ID,
      symbol: "WCTC",
      tokens: {
        wctc: wctcAddress,
        usdc: usdcAddress,
      }
    });
  } catch (error) {
    console.error("Wallet balances API error:", error);
    // Return zero balances with error details instead of throwing
    return NextResponse.json({
      address: null,
      wctcBalance: 0,
      usdcBalance: 0,
      chainId: CREDITCOIN_CHAIN_ID,
      symbol: "WCTC",
      error: "Failed to fetch wallet balances",
      details: String(error),
    }, { status: 200 }); // Return 200 with error details to prevent UI crash
  }
}
