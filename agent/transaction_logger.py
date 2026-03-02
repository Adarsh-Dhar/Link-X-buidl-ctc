"""
Transaction Logger for LinkX
Logs all x402 payments and swap transactions with full details
"""

import json
import os
from datetime import datetime
from pathlib import Path

class TransactionLogger:
    def __init__(self):
        self.log_dir = Path(__file__).parent
        self.tx_log_file = self.log_dir / "transaction_log.json"
        self.ensure_log_file()
    
    def ensure_log_file(self):
        """Create transaction log file if it doesn't exist"""
        if not self.tx_log_file.exists():
            with open(self.tx_log_file, 'w') as f:
                json.dump({"x402_payments": [], "swaps": []}, f, indent=2)
    
    def log_x402_payment(self, tx_hash, amount, recipient, node_id, node_name, data_type):
        """Log an x402 payment transaction"""
        try:
            with open(self.tx_log_file, 'r') as f:
                data = json.load(f)
            
            payment = {
                "timestamp": datetime.now().isoformat(),
                "tx_hash": tx_hash,
                "amount_usdc": float(amount),
                "recipient_wallet": recipient,
                "node_id": node_id,
                "node_name": node_name,
                "data_type": data_type,
                "status": "confirmed"
            }
            
            data["x402_payments"].append(payment)
            
            with open(self.tx_log_file, 'w') as f:
                json.dump(data, f, indent=2)
            
            # Print summary
            print(f"   📊 [TX LOG] x402 Payment recorded:")
            print(f"      TX: {tx_hash}")
            print(f"      Amount: {amount} USDC → {recipient}")
            print(f"      Node: {node_name} ({data_type})")
            
        except Exception as e:
            print(f"   ⚠️  [TX LOG] Failed to log x402 payment: {e}")
    
    def log_swap(self, tx_hash, token_in, token_out, amount_in, amount_out, price_impact, status="confirmed"):
        """Log a swap transaction"""
        try:
            with open(self.tx_log_file, 'r') as f:
                data = json.load(f)
            
            swap = {
                "timestamp": datetime.now().isoformat(),
                "tx_hash": tx_hash,
                "token_in": token_in,
                "token_out": token_out,
                "amount_in": float(amount_in),
                "amount_out": float(amount_out),
                "price_impact": float(price_impact) if price_impact else None,
                "status": status
            }
            
            data["swaps"].append(swap)
            
            with open(self.tx_log_file, 'w') as f:
                json.dump(data, f, indent=2)
            
            # Print summary
            direction = f"{token_in} → {token_out}"
            print(f"   📊 [TX LOG] Swap recorded:")
            print(f"      TX: {tx_hash}")
            print(f"      Direction: {direction}")
            print(f"      Amount: {amount_in} {token_in}")
            
        except Exception as e:
            print(f"   ⚠️  [TX LOG] Failed to log swap: {e}")
    
    def get_daily_summary(self):
        """Get summary of today's transactions"""
        try:
            with open(self.tx_log_file, 'r') as f:
                data = json.load(f)
            
            today = datetime.now().strftime("%Y-%m-%d")
            today_x402 = [tx for tx in data.get("x402_payments", []) 
                         if tx["timestamp"].startswith(today)]
            today_swaps = [tx for tx in data.get("swaps", []) 
                          if tx["timestamp"].startswith(today)]
            
            total_x402_spent = sum(tx["amount_usdc"] for tx in today_x402)
            
            return {
                "date": today,
                "x402_payments_count": len(today_x402),
                "x402_total_spent": total_x402_spent,
                "swaps_count": len(today_swaps),
                "x402_payments": today_x402,
                "swaps": today_swaps
            }
        except Exception as e:
            print(f"   ⚠️  [TX LOG] Failed to get summary: {e}")
            return None

# Global instance
_transaction_logger = None

def get_logger():
    global _transaction_logger
    if _transaction_logger is None:
        _transaction_logger = TransactionLogger()
    return _transaction_logger
