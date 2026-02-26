import { NextResponse } from "next/server";
import { ethers } from "ethers";
// import { creditcoinTestnet } from "thirdweb/chains"; // Using Creditcoin testnet

const DEFAULT_WCTC_ADDRESS = "0xYourCreditcoinWCTCAddress"; // WCTC (deployed)
const DEFAULT_TEST_WCTC_ADDRESS = "0xYourCreditcoinTestWCTCAddress"; // TestWCTC (legacy)
const DEFAULT_USDC_ADDRESS = "0xD2BE74974d5A50C2C131C9A0E9751c9449dc9888"; // Test USDC
const ERC20_ABI = [
  "function balanceOf(address account) view returns (uint256)",
  "function decimals() view returns (uint8)",
];

export async function GET() {

  try {
    const privateKey = process.env.WALLET_PRIVATE_KEY;
    if (!privateKey) {
      return NextResponse.json({ error: "WALLET_PRIVATE_KEY not set" }, { status: 500 });
    }

    const signer = new ethers.Wallet(privateKey);
    const walletAddress = signer.address;

    const envRpcUrl = process.env.RPC_URL || process.env.CREDITCOIN_RPC_URL || process.env.NEXT_PUBLIC_CREDITCOIN_RPC_URL;
    let rpcUrl = envRpcUrl;

    const clientId = process.env.THIRDWEB_CLIENT_ID;
    if (clientId && rpcUrl?.includes("thirdweb.com")) {
      const separator = rpcUrl.includes("?") ? "&" : "?";
      rpcUrl = `${rpcUrl}${separator}clientId=${clientId}`;
    }
    // Don't specify chainId - let ethers detect it from the RPC
    const provider = new ethers.JsonRpcProvider(rpcUrl);

    // Use checksummed addresses from ethers.getAddress() for proper EIP55 validation
    const wctcAddress = ethers.getAddress(process.env.NEXT_PUBLIC_WCTC_ADDRESS || process.env.WCTC_ADDRESS || DEFAULT_WCTC_ADDRESS);
    const testWctcAddress = ethers.getAddress(process.env.TEST_WCTC_ADDRESS || DEFAULT_TEST_WCTC_ADDRESS);
    const usdcAddress = ethers.getAddress(process.env.NEXT_PUBLIC_USDC_CONTRACT || process.env.USDC_CONTRACT || DEFAULT_USDC_ADDRESS);

    // Debug logs
    console.log("[balances API] rpcUrl:", rpcUrl);
    console.log("[balances API] wctcAddress:", wctcAddress);
    console.log("[balances API] testWctcAddress:", testWctcAddress);
    console.log("[balances API] usdcAddress:", usdcAddress);

    // Check if contract code exists at each address
    const [wctcCode, testWctcCode, usdcCode] = await Promise.all([
      provider.getCode(wctcAddress),
      provider.getCode(testWctcAddress),
      provider.getCode(usdcAddress),
    ]);
    if (wctcCode === "0x") {
      return NextResponse.json({ error: `No contract deployed at wctcAddress: ${wctcAddress}` }, { status: 500 });
    }
    if (testWctcCode === "0x") {
      return NextResponse.json({ error: `No contract deployed at testWctcAddress: ${testWctcAddress}` }, { status: 500 });
    }
    if (usdcCode === "0x") {
      return NextResponse.json({ error: `No contract deployed at usdcAddress: ${usdcAddress}` }, { status: 500 });
    }

    const wctcContract = new ethers.Contract(wctcAddress, ERC20_ABI, provider);
    const testWctcContract = new ethers.Contract(testWctcAddress, ERC20_ABI, provider);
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
      testWctcBalanceRaw,
      testWctcDecimals,
      usdcBalanceRaw,
      usdcDecimals,
    ] = await Promise.all([
      safeBalance(wctcContract, walletAddress),
      safeDecimals(wctcContract, 18),
      safeBalance(testWctcContract, walletAddress),
      safeDecimals(testWctcContract, 18),
      safeBalance(usdcContract, walletAddress),
      safeDecimals(usdcContract, 6),
    ]);

    const wctcBalance =
      parseFloat(ethers.formatUnits(wctcBalanceRaw, wctcDecimals)) +
      parseFloat(ethers.formatUnits(testWctcBalanceRaw, testWctcDecimals));
    const usdcBalance = parseFloat(ethers.formatUnits(usdcBalanceRaw, usdcDecimals));

    return NextResponse.json({
      address: walletAddress,
      wctcBalance,
      usdcBalance,
      tokens: {
        wctc: wctcAddress,
        testWctc: testWctcAddress,
        usdc: usdcAddress,
      }
    });
  } catch (error) {
    console.error("Wallet balances API error:", error);
    return NextResponse.json({ error: "Failed to fetch wallet balances", details: String(error) }, { status: 500 });
  }
}
