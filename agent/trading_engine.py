
import time
import uuid
from agent.wallet_manager import WalletManager

class TradingEngine:
    def __init__(self, wallet=None):
        self.wallet = wallet or WalletManager()

    def trade(self, *args, **kwargs):
        # Implement trading logic here
        pass
    def _get_tx_params(self, w3, nonce, gas_limit):
        """Build transaction parameters with proper gas handling for both legacy and EIP-1559 networks"""
        tx_params = {
            'from': self.wallet.address,
            'nonce': nonce,
            'gas': gas_limit,
            'chainId': w3.eth.chain_id
        }
        # Try to get gas price - if None, Web3 will estimate it
        try:
            gas_price = w3.eth.gas_price
            if gas_price:
                tx_params['gasPrice'] = int(gas_price * 1.2)
        except Exception:
            pass
        return tx_params

    async def execute_swap(self, token_in, token_out, amount_in, max_slippage=5.0):
        print(f"[TradingEngine] Swapping {amount_in} {token_in} to {token_out}...")
        try:
            w3 = self.wallet.w3
            from agent.tools import resolve_address, VVS_ROUTER_ADDR, ROUTER_ABI
            token_in_addr = resolve_address(token_in)
            token_out_addr = resolve_address(token_out)
            router_addr = resolve_address(VVS_ROUTER_ADDR)
            # Print balances and allowance
            erc20_abi = [
                {"constant":True,"inputs":[],"name":"decimals","outputs":[{"name":"","type":"uint8"}],"type":"function"},
                {"constant":True,"inputs":[{"name":"account","type":"address"}],"name":"balanceOf","outputs":[{"name":"","type":"uint256"}],"type":"function"},
                {"constant":True,"inputs":[{"name":"owner","type":"address"},{"name":"spender","type":"address"}],"name":"allowance","outputs":[{"name":"","type":"uint256"}],"type":"function"}
            ]
            erc20 = w3.eth.contract(address=token_in_addr, abi=erc20_abi)
            decimals = erc20.functions.decimals().call()
            balance = erc20.functions.balanceOf(self.wallet.address).call()
            allowance = erc20.functions.allowance(self.wallet.address, router_addr).call()
            print(f"[DEBUG] {token_in} balance: {balance / (10 ** decimals)}")
            print(f"[DEBUG] {token_in} allowance to router: {allowance / (10 ** decimals)}")


            # Convert amount_in to integer in token units
            amount_in_int = int(amount_in * (10 ** decimals))

            # Prepare swap
            router = w3.eth.contract(address=router_addr, abi=ROUTER_ABI)
            path = [token_in_addr, token_out_addr]
            # Estimate output
            try:
                amounts_out = router.functions.getAmountsOut(amount_in_int, path).call()
                min_out = int(amounts_out[-1] * (1 - max_slippage / 100))
                # Clamp min_out to at least 0
                if min_out < 0:
                    min_out = 0
                print(f"[DEBUG] Estimated output: {amounts_out[-1]} (min out: {min_out})")
            except Exception as e:
                print(f"[DEBUG] Could not estimate output: {e}")
                min_out = 1

            # Build transaction
            nonce = w3.eth.get_transaction_count(self.wallet.address)
            deadline = w3.eth.get_block('latest')['timestamp'] + 600
            swap_tx = router.functions.swapExactTokensForTokens(
                amount_in_int,
                min_out,
                path,
                self.wallet.address,
                deadline
            ).build_transaction(self._get_tx_params(w3, nonce, 300000))

            # Sign and send
            signed = w3.eth.account.sign_transaction(swap_tx, private_key=self.wallet.private_key)
            tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
            print(f"[DEBUG] Sent swap tx: {tx_hash.hex()}")
            print(f"[DEBUG] Waiting for receipt...")
            receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
            print(f"[DEBUG] Receipt: {receipt}")
            if receipt['status'] == 1:
                print(f"[TradingEngine] Swap executed successfully! Block: {receipt['blockNumber']}")
            else:
                print(f"[TradingEngine] Swap failed! Trying to get revert reason...")
                try:
                    tx = w3.eth.get_transaction(tx_hash)
                    # Build call transaction dict
                    call_tx = {
                        'to': tx['to'],
                        'from': tx['from'],
                        'data': tx['input'],
                        'value': tx['value'],
                    }
                    # Use the same block as the failed tx
                    revert_data = w3.eth.call(call_tx, block_identifier=receipt['blockNumber'])
                    # Decode revert reason if present
                    if revert_data and len(revert_data) > 4:
                        try:
                            from web3._utils.abi import decode_abi
                            reason = decode_abi(['string'], revert_data[4:])[0]
                            print(f"[TradingEngine] Revert reason: {reason}")
                        except Exception as decode_err:
                            print(f"[TradingEngine] Revert reason decode error: {decode_err}, raw: {revert_data.hex()}")
                    else:
                        print("[TradingEngine] Revert reason: <none returned>")
                except Exception as e:
                    print(f"[TradingEngine] Revert reason (exception): {e}")
        except Exception as e:
            print(f"[TradingEngine] Blockchain Execution Failed: {e}")
