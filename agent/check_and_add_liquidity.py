#!/usr/bin/env python3
"""
Check if USDC/WCTC pair exists and add initial liquidity if needed.
Run this before starting the trading system.
"""

import os
import sys
from web3 import Web3
from dotenv import load_dotenv
from pathlib import Path

# Explicitly specify the path to the .env file
load_dotenv(dotenv_path=Path(__file__).parent.parent / '.env')

# Debug: Print loaded environment variables
print("Loaded Environment Variables:")
for key, value in os.environ.items():
    if key.startswith("WCTC") or key.startswith("USDC"):
        print(f"{key}={value}")

RPC_URL = os.getenv("RPC_URL", "https://rpc.cc3-testnet.creditcoin.network")
PRIVATE_KEY = os.getenv("WALLET_PRIVATE_KEY")
FACTORY_ADDR = os.getenv("VVS_FACTORY_ADDR")
ROUTER_ADDR = os.getenv("VVS_ROUTER_ADDR")
USDC_ADDR = os.getenv("USDC_CONTRACT")
WCTC_ADDR = os.getenv("WCTC_ADDRESS")

FACTORY_ABI = [
    {"type":"function","name":"getPair","inputs":[{"name":"","type":"address"},{"name":"","type":"address"}],"outputs":[{"name":"","type":"address"}],"stateMutability":"view"},
    {"type":"function","name":"createPair","inputs":[{"name":"tokenA","type":"address"},{"name":"tokenB","type":"address"}],"outputs":[{"name":"pair","type":"address"}],"stateMutability":"nonpayable"}
]

ROUTER_ABI = [
    {"inputs":[{"internalType":"address","name":"tokenA","type":"address"},{"internalType":"address","name":"tokenB","type":"address"},{"internalType":"uint256","name":"amountADesired","type":"uint256"},{"internalType":"uint256","name":"amountBDesired","type":"uint256"},{"internalType":"uint256","name":"amountAMin","type":"uint256"},{"internalType":"uint256","name":"amountBMin","type":"uint256"},{"internalType":"address","name":"to","type":"address"},{"internalType":"uint256","name":"deadline","type":"uint256"}],"name":"addLiquidity","outputs":[{"internalType":"uint256","name":"amountA","type":"uint256"},{"internalType":"uint256","name":"amountB","type":"uint256"},{"internalType":"uint256","name":"liquidity","type":"uint256"}],"stateMutability":"nonpayable","type":"function"}
]

ERC20_ABI = [
    {"constant":False,"inputs":[{"name":"spender","type":"address"},{"name":"value","type":"uint256"}],"name":"approve","outputs":[{"name":"","type":"bool"}],"type":"function"},
    {"constant":True,"inputs":[{"name":"account","type":"address"}],"name":"balanceOf","outputs":[{"name":"","type":"uint256"}],"type":"function"},
    {"constant":True,"inputs":[],"name":"decimals","outputs":[{"name":"","type":"uint8"}],"type":"function"}
]

def main():
    print("🔍 Checking USDC/WCTC Liquidity Pool Status...")
    
    # Connect to blockchain
    w3 = Web3(Web3.HTTPProvider(RPC_URL))
    if not w3.is_connected():
        print("❌ Failed to connect to RPC")
        return 1
    
    account = w3.eth.account.from_key(PRIVATE_KEY)
    print(f"✅ Connected. Wallet: {account.address}")
    
    # Check if WCTC address is set
    if not WCTC_ADDR:
        print("❌ WCTC_ADDRESS environment variable is not set.")
        return 1
    # Check if pair exists
    factory = w3.eth.contract(address=Web3.to_checksum_address(FACTORY_ADDR), abi=FACTORY_ABI)
    usdc_addr = Web3.to_checksum_address(USDC_ADDR)
    wctc_addr = Web3.to_checksum_address(WCTC_ADDR)
    
    pair_address = factory.functions.getPair(usdc_addr, wctc_addr).call()
    print(f"\n📊 Pair Address: {pair_address}")
    
    if pair_address == "0x0000000000000000000000000000000000000000":
        print("❌ Pair does NOT exist!")
        print("\n💡 You need to:")
        print("   1. Create the pair (factory.createPair)")
        print("   2. Add initial liquidity (router.addLiquidity)")
        
        response = input("\n❓ Would you like to create the pair now? (yes/no): ")
        if response.lower() not in ['yes', 'y']:
            print("Exiting...")
            return 0
        
        # Create pair
        print("\n🏗️  Creating pair...")
        nonce = w3.eth.get_transaction_count(account.address)
        create_tx = factory.functions.createPair(usdc_addr, wctc_addr).build_transaction({
            'from': account.address,
            'nonce': nonce,
            'gas': 3000000,
            'gasPrice': int(w3.eth.gas_price * 1.2),
            'chainId': w3.eth.chain_id
        })
        
        signed = w3.eth.account.sign_transaction(create_tx, private_key=PRIVATE_KEY)
        tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
        print(f"⏳ Waiting for confirmation... TX: {tx_hash.hex()}")
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
        
        if receipt['status'] == 1:
            print("✅ Pair created!")
            pair_address = factory.functions.getPair(usdc_addr, wctc_addr).call()
            print(f"   Pair: {pair_address}")
        else:
            print("❌ Failed to create pair")
            return 1
        
        nonce += 1
        
        # Add liquidity
        print("\n💰 Now you need to add liquidity...")
        print("   Checking balances...")
        
        usdc = w3.eth.contract(address=usdc_addr, abi=ERC20_ABI)
        wctc = w3.eth.contract(address=wctc_addr, abi=ERC20_ABI)
        
        usdc_balance = usdc.functions.balanceOf(account.address).call()
        wctc_balance = wctc.functions.balanceOf(account.address).call()
        usdc_decimals = usdc.functions.decimals().call()
        wctc_decimals = wctc.functions.decimals().call()
        
        print(f"   USDC: {usdc_balance / (10 ** usdc_decimals):.2f}")
        print(f"   WCTC: {wctc_balance / (10 ** wctc_decimals):.2f}")
        
        if usdc_balance == 0 or wctc_balance == 0:
            print("\n❌ Insufficient balance to add liquidity")
            print("   You need both USDC and WCTC tokens")
            return 1
        
        # Use 10% of balance or minimum amounts
        usdc_amount = min(usdc_balance // 10, 100 * (10 ** usdc_decimals))
        wctc_amount = min(wctc_balance // 10, 100 * (10 ** wctc_decimals))
        
        print(f"\n💧 Adding liquidity:")
        print(f"   {usdc_amount / (10 ** usdc_decimals):.2f} USDC")
        print(f"   {wctc_amount / (10 ** wctc_decimals):.2f} WCTC")
        
        response = input("\n❓ Proceed? (yes/no): ")
        if response.lower() not in ['yes', 'y']:
            print("Exiting...")
            return 0
        
        router_addr = Web3.to_checksum_address(ROUTER_ADDR)
        
        # Approve USDC
        print("\n🔐 Approving USDC...")
        approve_tx = usdc.functions.approve(router_addr, usdc_amount * 2).build_transaction({
            'from': account.address,
            'nonce': nonce,
            'gas': 2000000,
            'gasPrice': int(w3.eth.gas_price * 1.2),
            'chainId': w3.eth.chain_id
        })
        signed = w3.eth.account.sign_transaction(approve_tx, private_key=PRIVATE_KEY)
        tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
        w3.eth.wait_for_transaction_receipt(tx_hash, timeout=60)
        print("✅ USDC approved")
        nonce += 1
        
        # Approve WCTC
        print("🔐 Approving WCTC...")
        approve_tx = wctc.functions.approve(router_addr, wctc_amount * 2).build_transaction({
            'from': account.address,
            'nonce': nonce,
            'gas': 2000000,
            'gasPrice': int(w3.eth.gas_price * 1.2),
            'chainId': w3.eth.chain_id
        })
        signed = w3.eth.account.sign_transaction(approve_tx, private_key=PRIVATE_KEY)
        tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
        w3.eth.wait_for_transaction_receipt(tx_hash, timeout=60)
        print("✅ WCTC approved")
        nonce += 1
        
        # Add liquidity
        print("\n💧 Adding liquidity to pool...")
        router = w3.eth.contract(address=router_addr, abi=ROUTER_ABI)
        import time
        deadline = int(time.time()) + 600

        liquidity_tx = router.functions.addLiquidity(
            usdc_addr,
            wctc_addr,
            usdc_amount,
            wctc_amount,
            usdc_amount * 95 // 100,  # 5% slippage
            wctc_amount * 95 // 100,
            account.address,
            deadline
        ).build_transaction({
            'from': account.address,
            'nonce': nonce,
            'gas': 10000000,
            'gasPrice': int(w3.eth.gas_price * 1.2),
            'chainId': w3.eth.chain_id
        })

        signed = w3.eth.account.sign_transaction(liquidity_tx, private_key=PRIVATE_KEY)
        tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
        print(f"⏳ Waiting for confirmation... TX: {tx_hash.hex()}")
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)

        if receipt['status'] == 1:
            print("✅ Liquidity added successfully!")
            print("   You can now start trading")
        else:
            print("❌ Failed to add liquidity")
            return 1
    else:
        print("✅ Pair EXISTS!")
        print("\n💡 The pool is ready. You can now swap tokens.")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
