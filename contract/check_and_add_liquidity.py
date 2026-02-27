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
load_dotenv(dotenv_path=".env")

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

import re
import json
def load_abi_from_ts(ts_path, export_name):
    with open(ts_path, 'r') as f:
        content = f.read()
    # Extract the array part
    match = re.search(r'=\s*(\[.*\])', content, re.DOTALL)
    if not match:
        raise ValueError(f"Could not find ABI array in {ts_path}")
    abi_str = match.group(1)
    # Convert JS/TS to valid JSON
    abi_str = abi_str.replace("'", '"')
    abi_str = abi_str.replace('true', 'true').replace('false', 'false').replace('null', 'null')
    return json.loads(abi_str)

FACTORY_ABI = load_abi_from_ts(Path(__file__).parent.parent / 'abi/vvsfactory.ts', 'VVSFactory_ABI')
ROUTER_ABI = load_abi_from_ts(Path(__file__).parent.parent / 'abi/vvsrouter.ts', 'VVSRouter_ABI')

ERC20_ABI = [
    {"constant":False,"inputs":[{"name":"spender","type":"address"},{"name":"value","type":"uint256"}],"name":"approve","outputs":[{"name":"","type":"bool"}],"type":"function"},
    {"constant":True,"inputs":[{"name":"account","type":"address"}],"name":"balanceOf","outputs":[{"name":"","type":"uint256"}],"type":"function"},
    {"constant":True,"inputs":[],"name":"decimals","outputs":[{"name":"","type":"uint8"}],"type":"function"}
]

def main():
    print("🔍 Checking USDC/WCTC Liquidity Pool Status...")
    # Debug: Print contract addresses
    print(f"FACTORY_ADDR: {FACTORY_ADDR}")
    print(f"ROUTER_ADDR: {ROUTER_ADDR}")
    print(f"USDC_ADDR: {USDC_ADDR}")
    print(f"WCTC_ADDR: {WCTC_ADDR}")
    # Connect to blockchain
    w3 = Web3(Web3.HTTPProvider(RPC_URL))
    if not w3.is_connected():
        print("❌ Failed to connect to RPC")
        return 1
    if not PRIVATE_KEY:
        print("❌ WALLET_PRIVATE_KEY environment variable is not set.")
        return 1
    account = w3.eth.account.from_key(PRIVATE_KEY)
    print(f"✅ Connected. Wallet: {account.address}")
    # Check if contract addresses are set
    if not FACTORY_ADDR:
        print("❌ VVS_FACTORY_ADDR environment variable is not set.")
        return 1
    if not ROUTER_ADDR:
        print("❌ VVS_ROUTER_ADDR environment variable is not set.")
        return 1
    if not USDC_ADDR:
        print("❌ USDC_CONTRACT environment variable is not set.")
        return 1
    if not WCTC_ADDR:
        print("❌ WCTC_ADDRESS environment variable is not set.")
        return 1
    # Check ABI loading
    if not FACTORY_ABI:
        print("❌ Failed to load FACTORY_ABI.")
        return 1
    if not ROUTER_ABI:
        print("❌ Failed to load ROUTER_ABI.")
        return 1
    try:
        factory = w3.eth.contract(address=Web3.to_checksum_address(FACTORY_ADDR), abi=FACTORY_ABI)
        usdc_addr = Web3.to_checksum_address(USDC_ADDR)
        wctc_addr = Web3.to_checksum_address(WCTC_ADDR)
        pair_address = factory.functions.getPair(usdc_addr, wctc_addr).call()
        print(f"\n📊 Pair Address: {pair_address}")
    except Exception as e:
        print("❌ Error calling getPair:", e)
        print("   Possible reasons: contract address is wrong, contract not deployed, ABI mismatch, or node not synced.")
        return 1

    if pair_address == "0x0000000000000000000000000000000000000000":
        print("❌ Pair does NOT exist!")
        print("\n💡 Creating pair via factory.createPair...")
        try:
            nonce = w3.eth.get_transaction_count(account.address)
            create_pair_tx = factory.functions.createPair(usdc_addr, wctc_addr).build_transaction({
                'from': account.address,
                'nonce': nonce,
                'gas': 2000000,
                'gasPrice': int(w3.eth.gas_price * 1.2),
                'chainId': w3.eth.chain_id
            })
            signed = w3.eth.account.sign_transaction(create_pair_tx, private_key=PRIVATE_KEY)
            tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
            print(f"⏳ Waiting for pair creation confirmation... TX: {tx_hash.hex()}")
            receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
            if receipt['status'] == 1:
                print("✅ Pair created successfully!")
                # Re-fetch pair address
                pair_address = factory.functions.getPair(usdc_addr, wctc_addr).call()
                print(f"   New Pair Address: {pair_address}")
            else:
                print("❌ Failed to create pair")
                return 1
        except Exception as e:
            print(f"❌ Error creating pair: {e}")
            return 1
        # Now proceed to add liquidity as usual
        # ...existing code for adding liquidity...
        PAIR_ABI = [
            {"constant":True,"inputs":[],"name":"getReserves","outputs":[{"name":"_reserve0","type":"uint112"},{"name":"_reserve1","type":"uint112"},{"name":"_blockTimestampLast","type":"uint32"}],"type":"function"}
        ]
        pair = w3.eth.contract(address=Web3.to_checksum_address(pair_address), abi=PAIR_ABI)
        try:
            reserves = pair.functions.getReserves().call()
            reserve0, reserve1 = reserves[0], reserves[1]
            print(f"   Reserves: {reserve0}, {reserve1}")
            # Add liquidity if reserves are zero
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
            usdc_amount = min(usdc_balance // 10, 100 * (10 ** usdc_decimals))
            wctc_amount = min(wctc_balance // 10, 100 * (10 ** wctc_decimals))
            print(f"\n💧 Adding liquidity:")
            print(f"   {usdc_amount / (10 ** usdc_decimals):.2f} USDC")
            print(f"   {wctc_amount / (10 ** wctc_decimals):.2f} WCTC")
            nonce = w3.eth.get_transaction_count(account.address)
            router_addr = Web3.to_checksum_address(ROUTER_ADDR)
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
                new_balance_usdc = usdc.functions.balanceOf(account.address).call()
                new_balance_wctc = wctc.functions.balanceOf(account.address).call()
                print(f"✅ Liquidity added successfully!")
                print(f"   New USDC Balance: {new_balance_usdc / (10 ** usdc_decimals):.2f}")
                print(f"   New WCTC Balance: {new_balance_wctc / (10 ** wctc_decimals):.2f}")
                print("   You can now start trading")
            else:
                print("❌ Failed to add liquidity")
                return 1
        except Exception as e:
            print(f"❌ Error checking reserves or adding liquidity: {e}")
            return 1
    else:
        print("✅ Pair EXISTS!")
        # Check reserves
        PAIR_ABI = [
            {"constant":True,"inputs":[],"name":"getReserves","outputs":[{"name":"_reserve0","type":"uint112"},{"name":"_reserve1","type":"uint112"},{"name":"_blockTimestampLast","type":"uint32"}],"type":"function"}
        ]
        pair = w3.eth.contract(address=Web3.to_checksum_address(pair_address), abi=PAIR_ABI)
        try:
            reserves = pair.functions.getReserves().call()
            reserve0, reserve1 = reserves[0], reserves[1]
            print(f"   Reserves: {reserve0}, {reserve1}")
            if reserve0 == 0 or reserve1 == 0:
                print("⚠️  Reserves are zero. Adding liquidity...")
                # ...existing code for adding liquidity...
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
                usdc_amount = min(usdc_balance // 10, 100 * (10 ** usdc_decimals))
                wctc_amount = min(wctc_balance // 10, 100 * (10 ** wctc_decimals))
                print(f"\n💧 Adding liquidity:")
                print(f"   {usdc_amount / (10 ** usdc_decimals):.2f} USDC")
                print(f"   {wctc_amount / (10 ** wctc_decimals):.2f} WCTC")
                nonce = w3.eth.get_transaction_count(account.address)
                router_addr = Web3.to_checksum_address(ROUTER_ADDR)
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
                    new_balance_usdc = usdc.functions.balanceOf(account.address).call()
                    new_balance_wctc = wctc.functions.balanceOf(account.address).call()
                    print(f"✅ Liquidity added successfully!")
                    print(f"   New USDC Balance: {new_balance_usdc / (10 ** usdc_decimals):.2f}")
                    print(f"   New WCTC Balance: {new_balance_wctc / (10 ** wctc_decimals):.2f}")
                    print("   You can now start trading")
                else:
                    print("❌ Failed to add liquidity")
                    return 1
            else:
                print("\n💡 The pool is ready. You can now swap tokens.")
        except Exception as e:
            print(f"❌ Error checking reserves or adding liquidity: {e}")
            return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
