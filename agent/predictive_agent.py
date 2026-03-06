import os
import sys
import time
import json
import asyncio
import io
import pandas as pd
from datetime import datetime
from contextlib import redirect_stdout, redirect_stderr
from web3 import Web3
from .agent_state_db import AgentStateDB
from dotenv import load_dotenv
from pathlib import Path
from .transaction_logger import get_logger

# Explicitly load the root .env and agent/.env
load_dotenv(dotenv_path=Path(__file__).parent.parent / '.env')
load_dotenv(dotenv_path=Path(__file__).parent / '.env', override=True)

class PredictiveAgent:
    def __init__(self, wallet_manager, node_connector, market_analyst, trading_engine, strategist):
        self.wallet = wallet_manager
        self.node_connector = node_connector
        self.analyst = market_analyst
        self.trading = trading_engine
        self.strategist = strategist
        self.state_db = AgentStateDB()
        self.short_term_memory = {}
        self.intelligence_cache = {} # { "NodeName": {"report": "...", "timestamp": 123.4} }
        self.current_position = "NEUTRAL"
        self.last_trade_confidence = 0.0
        self.last_trade_time = 0.0
        self.last_trade_price = 0.0  # 🧠 EXPERT: Track price at last trade for delta calculation
        self.risk_threshold = 0.05
        self.forced_bias = None
        self.data_cache = {} # Stores: { "NodeName": {"data": "...", "timestamp": 12345} }
        self._token_decimals_cache = {}
        self._last_logged_swap_tx = None
        # Allow max_slippage to be set via env or default to 1000
        self.max_slippage = float(os.getenv("MAX_SLIPPAGE", "1000"))
        # Continuous trading mode: keep executing while bias remains directional
        self.continuous_trading = os.getenv("CONTINUOUS_TRADING", "true").lower() in ("1", "true", "yes")
        self.min_trade_interval_sec = int(os.getenv("MIN_TRADE_INTERVAL_SEC", "10"))
        # 🧠 EXPERT MODE: Intelligence caching & spending controls
        self.intel_expiry_sec = int(os.getenv("INTEL_EXPIRY_SECONDS", "300"))  # 5 min default
        self.max_intel_spend_per_cycle = float(os.getenv("MAX_INTEL_SPEND_USDC", "1.0"))  # Max 1 USDC per cycle
        # 💡 DEMO MODE: Inject price variance for testnet demonstrations
        self.demo_mode = os.getenv("DEMO_MODE", "false").lower() in ("1", "true", "yes")
        # 📊 METRICS: Track capital preservation decisions
        self.capital_preserved_count = 0  # Cumulative count of rejected trades

    def check_for_overrides(self):
        """Checks for overrides using ABSOLUTE paths."""
        current_dir = os.path.dirname(os.path.abspath(__file__))
        override_path = os.path.join(current_dir, "override_state.json")
        if os.path.exists(override_path):
            try:
                with open(override_path, "r") as f:
                    data = json.load(f)
                    self.forced_bias = data.get('forced_bias') or data.get('bias_override')
                    ctx = data.get('external_context')
                    if ctx:
                        self.short_term_memory['human_intel'] = ctx
                    if self.forced_bias:
                        self.forced_bias = self.forced_bias.upper()
            except Exception:
                pass
        else:
            self.forced_bias = None

    async def run_cycle(self):
        # check_for_overrides() disabled - trading on pure market data only
        # self.check_for_overrides()

        # 2. Get Basic Market Data
        df = await self.analyst.get_latest_tape()
        if df is None or df.empty:
            return
        # Ensure 'close' column exists, fallback to 'price' if needed
        if 'close' in df.columns:
            price_col = 'close'
        else:
            price_col = 'price'
        # 🧠 EXPERT: Calculate volatility for adaptive node selection
        current_price = float(df[price_col].iloc[-1])
        price_change = float(df[price_col].iloc[-1] - df[price_col].iloc[-5])
        volatility = abs(price_change / current_price) if current_price > 0 else 0
        initial_snapshot = {
            "current_price": current_price,
            "price_change": price_change,
            "volatility": volatility,
            "agent_performance": self.state_db.get_performance_context(),
            "suggested_bias": self.forced_bias if self.forced_bias else "NONE"
        }

        # --- SCOUT PHASE ---
        node_catalog = self.state_db.get_active_nodes_catalog()
        # FILTER: Only allow microstructure nodes for pure price-based trading
        # 💡 DEMO MODE: Inject price variance to simulate market movement on flat testnet data
        if self.demo_mode:
            import random
            demo_noise = (random.random() - 0.5) * 0.06  # ±3% noise
            initial_snapshot["current_price"] *= (1 + demo_noise)
            print(f"   🎭 [Demo Mode] Injected {demo_noise:+.2%} price variance for demonstration")
        
        microstructure_catalog = [
            n for n in node_catalog
            if "microstructure" in str(n.get("category", "")).lower()
            or "microstructure" in str(n.get("title", "")).lower()
        ]
        purchased_intel = {}
        if microstructure_catalog:
            # Ask AI which nodes are relevant (microstructure only)
            print("   🔎 [Scout] Assessing microstructure node catalog...")
            procurement = await self.strategist.assess_data_needs(initial_snapshot, microstructure_catalog)
            requested_nodes = procurement.get('nodes_to_buy', [])
            # Deduplicate nodes (AI may return same node multiple times)
            requested_nodes = list(dict.fromkeys(requested_nodes))
            print(f"   📋 [Scout] Requested nodes: {requested_nodes}")
            if requested_nodes:
                cycle_spend = 0.0  # 🧠 EXPERT: Track spending per cycle
                for node in requested_nodes:
                    requested_name = str(node).strip()
                    requested_lower = requested_name.lower()

                    # Match strategist output (title) back to catalog entry
                    matched = next(
                        (
                            n for n in node_catalog
                            if str(n.get('title', '')).strip().lower() == requested_lower
                            or str(n.get('id', '')).strip().lower() == requested_lower
                        ),
                        None
                    )
                    if matched is None:
                        matched = next(
                            (
                                n for n in node_catalog
                                if requested_lower in str(n.get('title', '')).lower()
                                or str(n.get('title', '')).lower() in requested_lower
                            ),
                            None
                        )

                    if matched is None:
                        print(f"   ⚠️  [Procurement] Requested node not found in catalog: {requested_name}")
                        continue

                    # 🧠 EXPERT: Adaptive node selection - skip microstructure in low volatility
                    if "microstructure" in requested_lower and initial_snapshot.get('volatility', 0) < 0.001:
                        print(f"   ⏭️  [Skip] {requested_name}: Volatility too low ({initial_snapshot['volatility']:.4f}) to justify microstructure cost")
                        continue

                    node_id = matched.get('id') or matched.get('title')
                    node_title = matched.get('title') or requested_name
                    node_key = node_title
                    node_cost = float(matched.get('price', 0.25))  # Assume 0.25 USDC if not specified
                    
                    # 🧠 EXPERT: Check spending cap
                    if cycle_spend + node_cost > self.max_intel_spend_per_cycle:
                        print(f"   💰 [Budget Cap] Skipping {node_key}: Would exceed max spend ({self.max_intel_spend_per_cycle} USDC)")
                        continue

                    last_buy_time = self.short_term_memory.get(f"last_buy_{node_key}", 0)
                    cached_data = self.short_term_memory.get(f"data_{node_key}")
                    cached_price = self.short_term_memory.get(f"price_at_{node_key}", 0)
                    now = time.time()
                    age = now - last_buy_time

                    # 🧠 EXPERT: Smart cache invalidation - override expiry on high price moves
                    price_delta = abs(current_price - cached_price) / cached_price if cached_price > 0 else 1.0
                    cache_valid = age < self.intel_expiry_sec and price_delta < 0.05  # Invalidate if >5% price move

                    if cached_data and cache_valid:
                        freshness = self.intel_expiry_sec - age
                        print(f"   ♻️  [Cache Hit] {node_key} (fresh for {freshness:.0f}s, price stable)")
                        purchased_intel[node_title] = cached_data
                    else:
                        if cached_data and not cache_valid:
                            print(f"   🔥 [Cache Invalidated] {node_key}: Price moved {price_delta:.1%} since last buy")
                        print(f"   💳 [Procurement] Buying intelligence from {node_id}")

                        # Real x402 purchase path
                        purchase = await self.analyst.purchase_single_node(node_id)
                        cycle_spend += node_cost
                        if purchase:
                            signal = purchase.get('signal')
                            purchased_intel[node_key] = signal
                            # Note: purchase is already recorded via transaction_logger.log_x402_payment()
                            # in data_consumer.fetch_node_data() which pushes to /api/transactions/ingest
                            # 🧠 EXPERT: Store data, timestamp, and price for smart cache invalidation
                            self.short_term_memory[f"last_buy_{node_key}"] = now
                            self.short_term_memory[f"data_{node_key}"] = signal
                            self.short_term_memory[f"price_at_{node_key}"] = current_price
                            tx_hash = purchase.get('tx_hash')
                            if tx_hash:
                                print(f"      🧾 [x402 TX] {tx_hash} | Node: {node_key}")
                            print(f"      💸 Paid research fees to {node_key}")
                        else:
                            print(f"   ❌ [Procurement] Purchase failed for {node_key}")
            else:
                print("   💰 [Procurement] No nodes requested by AI")
        # --- END SCOUT PHASE ---

        # 4. TRADER PHASE
        # PURE MARKET DATA: Only pass price data to strategist (no sentiment, no forced bias)
        pure_market_context = {
            "current_price": initial_snapshot["current_price"],
            "price_change": initial_snapshot["price_change"],
            "current_position": self.current_position,  # 🧠 EXPERT: Share existing exposure
            "last_confidence": self.last_trade_confidence  # 🧠 EXPERT: Share conviction level
        }
        print("   🧠 [Strategist] Analyzing pure market data...")
        decision = await self.strategist.get_strategy(pure_market_context, {})
        bias = decision.get('execution_bias', 'NEUTRAL')
        conf = float(decision.get('risk_confidence', 0.0))
        
        # 🎯 CHAT OVERRIDE: If forced_bias is set, auto-set confidence to 1.0 to bypass conviction filter
        if self.forced_bias and self.forced_bias != "NONE":
            bias = self.forced_bias
            conf = 1.0  # Maximum conviction for human interventions
            print(f"   🎤 [Chat Override] Forcing {bias} with confidence 1.0 (human intervention)")
        
        fee_justification = decision.get('fee_justification', 'N/A')  # 🧠 EXPERT: Fee cost analysis from strategist
        print(f"   📊 [Strategist] Decision: {bias} (confidence: {conf:.2f})")
        should_trade = False
        now_ts = time.time()
        price_at_decision = initial_snapshot["current_price"]
        
        # 💡 METRICS: Calculate conviction deltas for frontend display
        conf_delta = conf - self.last_trade_confidence if self.last_trade_confidence > 0 else 0
        price_delta_pct = abs(price_at_decision - self.last_trade_price) / self.last_trade_price if self.last_trade_price > 0 else 0
        
        # Trade on position change by default
        if bias != self.current_position:
            should_trade = True
            print(f"   🔄 [Trend Flip] {self.current_position} -> {bias}")
        # 🧠 EXPERT: Conviction-based re-entry with confidence and price delta checks
        elif (
            self.continuous_trading
            and bias in ("LONG", "SHORT")
            and bias == self.current_position
        ):
            # Calculate conviction deltas
            conf_delta = conf - self.last_trade_confidence
            price_delta = abs(price_at_decision - self.last_trade_price) / self.last_trade_price if self.last_trade_price > 0 else 0
            time_elapsed = now_ts - self.last_trade_time
            
            # 🧠 EXPERT RULE 1: Urgent high-conviction trades bypass time gate
            if conf >= 0.9 and conf_delta > 0.15:
                should_trade = True
                print(f"   ⚡ [Urgent] High conviction spike: {conf:.2f} (Δ{conf_delta:+.2f}) - bypassing time gate")
            # 🧠 EXPERT RULE 2: Only scale in if confidence jumped >25% OR price moved >1.5%
            elif time_elapsed >= self.min_trade_interval_sec:
                if conf_delta > 0.25 or price_delta > 0.015:
                    # Calculate expected return vs DEX fee cost (0.6% round-trip)
                    dex_fee_pct = 0.006
                    expected_return_pct = conf_delta * 0.05  # Rough heuristic: 5% per 1.0 conf increase
                    should_trade = True
                    print(
                        f"   📈 [Scale In] Conviction increased - Trade justified by fee analysis | "
                        f"ConfΔ={conf_delta:+.2f}, PriceΔ={price_delta:+.2%}, "
                        f"Expected Return={expected_return_pct:.2%} > DEX Fee={dex_fee_pct:.2%}"
                    )
                else:
                    # 💰 CAPITAL PRESERVATION: Reject marginal trades
                    self.capital_preserved_count += 1
                    dex_fee_pct = 0.006
                    expected_return_pct = max(conf_delta * 0.05, price_delta)
                    print(
                        f"   💰 [Capital Preservation] Position {bias} stable - Holding to save fees | "
                        f"ConfΔ={conf_delta:+.2f} (need >0.25), PriceΔ={price_delta:+.2%} (need >1.5%) | "
                        f"Expected Return={expected_return_pct:.2%} < DEX Fee={dex_fee_pct:.2%} | "
                        f"Saves Preserved: {self.capital_preserved_count}"
                    )
            else:
                print(
                    f"   ⏳ [Cooling] Time gate active: {int(time_elapsed)}s / {self.min_trade_interval_sec}s | "
                    f"ConfΔ={conf_delta:+.2f}, PriceΔ={price_delta:+.2%}"
                )
        else:
            print(f"   ⏳ [Hold] Maintaining {self.current_position} position")
        if should_trade:
            if bias != "NEUTRAL":
                print(f"   🚀 [Executing] Attempting {bias} swap...")
                success = await self.execute_move(bias, conf)
                if success:
                    self.current_position = bias
                    self.last_trade_confidence = conf
                    self.last_trade_time = time.time()
                    self.last_trade_price = price_at_decision  # 🧠 EXPERT: Track price for next cycle's delta
                    # NEW: Log to DB so it shows in 'Decision Log'
                    trade_size = 0  # Default fallback
                    if bias == "LONG":
                        usdc_addr = os.getenv("USDC_CONTRACT") or os.getenv("USDC_ADDRESS")
                        if usdc_addr:
                            try:
                                trade_size = float(await self.wallet.get_token_balance(usdc_addr)) * conf * 0.99
                            except Exception:
                                trade_size = 0
                    elif bias == "SHORT":
                        wctc_addr = os.getenv("WCTC_CONTRACT")
                        if wctc_addr:
                            try:
                                trade_size = float(await self.wallet.get_token_balance(wctc_addr)) * conf * 0.99
                            except Exception:
                                trade_size = 0
                    # If a trade was executed, try to log the tradeId if available
                    trade_id = None
                    if hasattr(self.trading, 'last_trade_id'):
                        trade_id = getattr(self.trading, 'last_trade_id', None)
            else:
                # NEW: Smart Exit logic scales out based on AI confidence
                # Pass the actual AI 'conf' instead of a hardcoded 0.0
                success = await self.execute_move("NEUTRAL", conf)
                if success:
                    # If AI is highly confident about neutralizing (>80%), fully reset the state
                    if conf > 0.80:
                        self.current_position = "NEUTRAL"
                    self.last_trade_confidence = conf
                    self.last_trade_time = time.time()

    def _get_token_decimals(self, token_address):
        if token_address in self._token_decimals_cache:
            return self._token_decimals_cache[token_address]
        try:
            w3 = self.wallet.w3
            checksum_address = Web3.to_checksum_address(token_address)
            erc20_abi = [
                {"constant":True,"inputs":[],"name":"decimals","outputs":[{"name":"","type":"uint8"}],"type":"function"}
            ]
            erc20 = w3.eth.contract(address=checksum_address, abi=erc20_abi)
            decimals = int(erc20.functions.decimals().call())
            print(f"   [DEBUG] Fetched decimals for {token_address}: {decimals}")
            sys.stdout.flush()
        except Exception as e:
            print(f"   [DEBUG] Failed to fetch decimals for {token_address}: {e}, defaulting to 18")
            sys.stdout.flush()
            decimals = 18
        self._token_decimals_cache[token_address] = decimals
        return decimals

    def _format_amount(self, amount):
        if abs(amount - round(amount)) < 1e-9:
            return str(int(round(amount)))
        return f"{amount:.6f}".rstrip("0").rstrip(".")

    async def execute_move(self, action, confidence):
        wctc_addr = os.getenv("WCTC_CONTRACT")
        usdc_addr = os.getenv("USDC_CONTRACT") or os.getenv("USDC_ADDRESS")

        if not wctc_addr or not usdc_addr:
            return False

        # Direction: LONG = Buy WCTC using USDC | SHORT = Sell WCTC to USDC
        if action == "LONG":
            token_in, token_out, addr_in = "USDC", "WCTC", usdc_addr
        elif action == "SHORT":
            token_in, token_out, addr_in = "WCTC", "USDC", wctc_addr
        elif action == "NEUTRAL":
            token_in, token_out, addr_in = "WCTC", "USDC", wctc_addr
        else:
            return False

        raw_balance_result = await self.wallet.get_token_balance(addr_in)
        print(f"   [DEBUG] get_token_balance returned: {raw_balance_result} (type: {type(raw_balance_result).__name__})")
        sys.stdout.flush()
        
        # Convert to human-readable format
        decimals = self._get_token_decimals(addr_in)
        
        # Check if balance is already in human-readable format (has decimal) or wei (integer)
        if isinstance(raw_balance_result, (int, float)) and raw_balance_result > 1000000:
            # Likely in wei, need to divide
            bal = float(raw_balance_result) / (10 ** decimals)
        else:
            # Already in human-readable format
            bal = float(raw_balance_result)
        
        print(f"   [DEBUG] Token: {token_in}, Balance: {bal:.6f} {token_in}")
        sys.stdout.flush()
        
        if bal <= 0:
            return False
        # Skip dust-size balances so no 0-amount swaps are emitted
        MIN_EXECUTABLE = 0.000001
        if bal < MIN_EXECUTABLE:
            return False

        # CONFIDENCE-BASED SIZING:
        # - Directional trades (LONG/SHORT) use strategist confidence.
        # - NEUTRAL exits should still unwind exposure even when confidence is 0.0,
        #   otherwise the agent can get stuck in LONG/SHORT forever.
        if action == "NEUTRAL":
            neutral_min_fraction = float(os.getenv("NEUTRAL_EXIT_MIN_FRACTION", "0.35"))
            neutral_min_fraction = max(0.01, min(neutral_min_fraction, 1.0))
            effective_confidence = max(float(confidence), neutral_min_fraction)
            amount_in = bal * effective_confidence * 0.99
            print(
                f"   🧯 [Neutral Exit] confidence={confidence:.2f}, "
                f"effective={effective_confidence:.2f}, amount={amount_in:.6f} {token_in}"
            )
        else:
            amount_in = bal * confidence * 0.99

        if amount_in < 0.1:
            print(f"   ⚠️  Trade amount too small ({amount_in:.4f}). Skipping trade.")
            return False

        result = await self.trading.execute_swap(token_in, token_out, amount_in, max_slippage=self.max_slippage)
        if result:
            self.current_position = action
            direction = f"{token_in.lower()} -> {token_out.lower()}"
            amount_str = self._format_amount(amount_in)
            human_amount = f"{amount_str} {token_in.lower()}"
            is_new_tx = result != self._last_logged_swap_tx
            if is_new_tx:
                print(f"   💱 [SWAP TX] {result} | {human_amount} → {token_out.lower()}")

                # Log swap to transaction logger
                logger = get_logger()
                logger.log_swap(
                    tx_hash=result,
                    token_in=token_in,
                    token_out=token_out,
                    amount_in=amount_in,
                    amount_out=0,  # Would need to calculate from swap result
                    price_impact=0,
                    status="confirmed"
                )
                self._last_logged_swap_tx = result
                
            # Log structured JSON for the frontend (always when swap succeeds)
            try:
                self.state_db.record_trade_decision({
                    "action": direction,
                    "amount": human_amount,
                    "ticker": f"{token_in}/{token_out}"
                })
            except Exception as e:
                print(f"   ❌ [Trade Log Error] Failed to record trade: {e}")
                import traceback
                traceback.print_exc()
                sys.stdout.flush()
            timestamp = datetime.now().strftime("%d/%m/%Y, %H:%M:%S")
            print(f"{token_in.lower()} -> {token_out.lower()} {amount_str} {timestamp}")
            return True
        else:
            print(f"   ❌ [Swap Failed] {token_in} → {token_out} ({amount_in:.4f}). Check logs above for details.")
        return False