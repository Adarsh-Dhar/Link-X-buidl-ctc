#!/usr/bin/env python3
"""
Wrap some native CTC to WCTC tokens.
"""


import os
import sys
import importlib.util
from web3 import Web3
from dotenv import load_dotenv


load_dotenv()

# Dynamically import WCTC_ABI from abi/wctc.ts
def import_wctc_abi():
    abi_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '../abi/wctc.ts'))
    spec = importlib.util.spec_from_file_location('wctc_abi', abi_path)
    wctc_abi_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wctc_abi_module)
    return wctc_abi_module.CTC_ABI


RPC_URL = os.getenv("RPC_URL", "https://rpc.cc3-testnet.creditcoin.network")
PRIVATE_KEY = os.getenv("WALLET_PRIVATE_KEY")
WCTC_ADDR = os.getenv("WCTC_ADDRESS")
WCTC_ABI = import_wctc_abi()


def main():
    print("🌊 Wrapping CTC to WCTC...")
    
    # Connect
    w3 = Web3(Web3.HTTPProvider(RPC_URL))
    if not w3.is_connected():
        print("❌ Failed to connect to RPC")
        return 1
    
    account = w3.eth.account.from_key(PRIVATE_KEY)
    print(f"✅ Connected. Wallet: {account.address}")
    
    # Check native balance
    native_balance = w3.eth.get_balance(account.address)
    print(f"   Native CTC: {w3.from_wei(native_balance, 'ether'):.4f}")
    
    if native_balance == 0:
        print("❌ No CTC to wrap!")
        return 1
    
    # Wrap 100 CTC (or less if balance is low)
    amount_to_wrap = min(native_balance // 2, w3.to_wei(100, 'ether'))
    print(f"\n💧 Wrapping {w3.from_wei(amount_to_wrap, 'ether'):.2f} CTC to WCTC...")

    wctc = w3.eth.contract(address=Web3.to_checksum_address(WCTC_ADDR), abi=WCTC_ABI)
    
    nonce = w3.eth.get_transaction_count(account.address)
    deposit_tx = wctc.functions.deposit().build_transaction({
        'from': account.address,
        'value': amount_to_wrap,
        'nonce': nonce,
        'gas': 1000000,
        'gasPrice': int(w3.eth.gas_price * 1.2),
        'chainId': w3.eth.chain_id
    })

    signed = w3.eth.account.sign_transaction(deposit_tx, private_key=PRIVATE_KEY)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    print(f"⏳ Waiting for confirmation... TX: {tx_hash.hex()}")
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)

    if receipt['status'] == 1:
        balance = wctc.functions.balanceOf(account.address).call()
        decimals = wctc.functions.decimals().call()
        print(f"✅ Wrapped successfully!")
        print(f"   WCTC Balance: {balance / (10 ** decimals):.2f}")
        print("\n💡 Now run: python check_and_add_liquidity.py")
    else:
        print("❌ Failed to wrap CTC")
        print(f"   Transaction reverted. Check: {tx_hash.hex()}")
        print(f"   This might mean WCTC contract doesn't have deposit() function")
        print(f"   Try minting WCTC directly if it has a mint function")
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
