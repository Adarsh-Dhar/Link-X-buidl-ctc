# ==========================================
# 🧠 LinkX Production-Ready Tools & Brain
# ==========================================
import json
import os
import time
import re
from datetime import datetime

import httpx

from web3 import Web3
from dotenv import load_dotenv

# --- VVS ROUTER ABI (imported from abi/vvsrouter.ts) ---
import pathlib

# Load the ABI from the TypeScript file (as a Python list)
VVSROUTER_ABI_PATH = os.path.join(os.path.dirname(__file__), '..', 'abi', 'vvsrouter.ts')
def _load_vvsrouter_abi():
    try:
        with open(VVSROUTER_ABI_PATH, 'r') as f:
            content = f.read()
        import re, json
        match = re.search(r'VVSRouter_ABI\s*=\s*(\[.*\])', content, re.DOTALL)
        if match:
            abi_json = match.group(1)
            return json.loads(abi_json)
    except Exception as e:
        print(f"[tools.py] Warning: Could not load VVSRouter_ABI: {e}")
    return []

ROUTER_ABI = _load_vvsrouter_abi()

# Load VVS_ROUTER_ADDR from environment and export as Python variable
VVS_ROUTER_ADDR = os.getenv("VVS_ROUTER_ADDR")

load_dotenv()

# --- 1. ALPHA STRATEGIST (THE BRAIN) ---

class AlphaStrategist:
    def __init__(self, api_key=None):
        self.api_key = api_key or os.getenv("GITHUB_API_KEY")
        if not self.api_key:
            raise ValueError("❌ GITHUB_API_KEY required for pure market-data trading. No fallback available.")
        endpoint = (os.getenv("AI_BASE_URL") or "https://models.inference.ai.azure.com").rstrip("/")
        self.chat_url = f"{endpoint}/chat/completions"
        self.model_name = os.getenv("AI_MODEL", "gpt-4o-mini")
        self.min_call_gap_sec = int(os.getenv("AI_CALL_GAP_SEC", "60"))
        self._last_model_call_ts = 0.0
        self.system_prompt = (
            "You are a world-class trading strategist and autonomous economic actor. "
            "Analyze the provided market data and recommend the optimal trading action. "
            "ALWAYS respond in JSON with these fields: "
            "'execution_bias' (LONG, SHORT, or NEUTRAL), "
            "'risk_confidence' (a float between 0.0 and 1.0), "
            "'reasoning' (your analysis), and "
            "'expected_move_pct' (expected absolute move as decimal, e.g. 0.012 for 1.2%), and "
            "'fee_justification' (explain if the expected profit exceeds the 0.6% round-trip DEX fee cost). "
            "CONFIDENCE CALCULATION: You must calculate confidence based on the strength of the Technical Trend. "
            "Base your decision PURELY on price data - no sentiment or external context allowed. "
            "NEVER repeat the same confidence number every cycle; vary it based on the exact price change decimals. "
            "FEE AWARENESS: When suggesting a scale-in to an existing position, calculate if the expected return justifies "
            "paying 0.6% in DEX fees (0.3% per swap × 2 swaps). Only recommend trades where profit potential > transaction costs. "
            "LIQUIDITY RULE: If low_usdc_mode=true and usdc_balance is below threshold, prioritize SHORT or NEUTRAL unless LONG conviction is exceptional. "
            "If you are uncertain, set execution_bias to NEUTRAL and risk_confidence to 0.0. "
            "RULES: 4. PATIENCE: If you are currently in a position (LONG/SHORT), do not suggest a reversal (FLIP) unless the technical change is greater than 10.0 points. Small fluctuations should be handled as NEUTRAL or HOLD to save on slippage costs."
        )

    # REMOVED: Local fallback logic
    # All AI failures will now raise exceptions and show raw errors

    async def assess_data_needs(self, market_snapshot, node_catalog):
        # Pre-process: Calculate 'Seconds Since Last Buy' for the AI
        from datetime import datetime
        import json
        for n in node_catalog:
            sec_ago = 999999
            if n.get('last_bought_at'):
                try:
                    dt = datetime.fromisoformat(n['last_bought_at'].replace('Z', ''))
                    sec_ago = (datetime.utcnow() - dt).total_seconds()
                except: pass
            n['seconds_since_last_buy'] = int(sec_ago)

        scout_prompt = f"""
        You are a Data Procurement Officer deciding whether each node is worth its x402 cost.
        MARKET: {json.dumps(market_snapshot)}
        CATALOG: {json.dumps(node_catalog)}

        OBJECTIVE:
        - Use node metadata (title, category, description, reliability, recency) to decide procurement necessity.
        - Prefer cached/fresh node intel if still relevant.
        - If uncertainty is high, buy multiple complementary nodes in a single cycle.

        REASONING RULES:
        1) Score each node necessity from 0-100 based on expected edge / cost.
        2) If market volatility or trend shift is significant, select 1-3 nodes.
        3) If data appears fresh/relevant, buy nothing.
        4) If low_usdc_mode=true, be stricter on costs: only buy high-necessity nodes.
        5) Never repeat duplicate node names.

        Respond ONLY in JSON with shape:
        {{
          "nodes_to_buy": ["Exact Node Name", "Exact Node Name"],
          "necessity_scores": {{"Exact Node Name": 0-100}},
          "reasoning": "..."
        }}
        """
        try:
            response = await self._generate_content(scout_prompt)
            parsed = json.loads(response)
            if not isinstance(parsed, dict):
                return {"nodes_to_buy": [], "necessity_scores": {}, "reasoning": "Invalid response shape"}
            parsed.setdefault("nodes_to_buy", [])
            parsed.setdefault("necessity_scores", {})
            parsed.setdefault("reasoning", "")
            # sanitize node list
            parsed["nodes_to_buy"] = [str(n).strip() for n in parsed["nodes_to_buy"] if str(n).strip()]
            return parsed
        except Exception as e:
            if "429" in str(e) or "Too Many Requests" in str(e):
                print(f"   ⏳ [Scout] Rate limited. Skipping AI node selection this cycle.")
                return {"nodes_to_buy": [], "necessity_scores": {}, "reasoning": "Rate limited - conservative fallback"}
            print(f"   ❌ Scout Error: {e}")
            raise

    async def get_strategy(self, market_data, memory):
        # No fallback - AI must be available

        import re  # only re is needed here, json is already imported at top
        user_message = (
            f"MARKET SNAPSHOT: {json.dumps(market_data, indent=2)}\n"
            f"INTEL MEMORY: {json.dumps(memory, indent=2)}"
        )
        try:
            response = await self._generate_content(user_message, system_override=self.system_prompt)
            # Try to parse JSON from the response
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(0))
            # If not JSON, try to extract key info from the text
            print(f"   ⚠️ Strategist: No JSON found in LLM response. Attempting to parse key info.")
            # Simple heuristic: look for LONG/SHORT/NEUTRAL in text
            bias = "NEUTRAL"
            if "long" in response.lower():
                bias = "LONG"
            elif "short" in response.lower():
                bias = "SHORT"

            # Try to extract risk/confidence if bias is not NEUTRAL
            risk = None
            if bias != "NEUTRAL":
                # Look for a number in the first 2 sentences
                sentences = response.split('.')
                first_two = '.'.join(sentences[:2])
                numbers = [float(n) for n in re.findall(r'\b\d+\.?\d*\b', first_two)]
                for n in numbers:
                    if 0.0 < n <= 1.0:
                        risk = n
                        break
                    elif 1.0 < n <= 10.0:
                        # If LLM gives 1-10 scale, normalize to 0-1
                        risk = n / 10.0
                        break
            if risk is not None:
                return {"execution_bias": bias, "risk_confidence": risk, "reasoning": response.strip()}
            else:
                return {"execution_bias": "NEUTRAL", "risk_confidence": 0.0, "reasoning": response.strip() + " (No valid confidence found, defaulting to NEUTRAL)"}
        except Exception as e:
            print(f"   ❌ Strategist Error: {e}")
            raise  # No fallback - show raw error

    async def _generate_content(self, content, system_override=None):
        import asyncio

        # Global pacing for this strategist instance to avoid 429s
        now = time.time()
        elapsed = now - self._last_model_call_ts
        if elapsed < self.min_call_gap_sec:
            wait_s = self.min_call_gap_sec - elapsed
            print(f"   ⏳ [AI RateLimit] Waiting {wait_s:.1f}s before next model call...")
            await asyncio.sleep(wait_s)

        messages = [
            {"role": "system", "content": system_override or "You are a helpful assistant."},
            {"role": "user", "content": content}
        ]
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model_name,
            "messages": messages,
            "temperature": 0.2
        }
        text = ""
        async with httpx.AsyncClient() as client:
            last_error = None
            for attempt in range(3):
                try:
                    self._last_model_call_ts = time.time()
                    response = await client.post(self.chat_url, headers=headers, json=payload, timeout=60)
                    response.raise_for_status()
                    data = response.json()
                    text = data["choices"][0]["message"]["content"]
                    break
                except Exception as e:
                    last_error = e
                    if "429" in str(e):
                        # Fail fast on rate-limit; caller fallback will keep pipeline moving.
                        print("   ⚠️ [AI RateLimit] 429 received. Using local fallback path.")
                        raise last_error
                    if attempt < 2:
                        await asyncio.sleep(1.5 * (attempt + 1))
                        continue
                    raise last_error
        # Robustly extract JSON even if there is markdown or leading text
        import re
        # Try to find JSON object (stops at first complete closing brace)
        json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text, re.DOTALL)
        if json_match:
            return json_match.group(0)
        return text.strip()

# --- Token address resolver ---
def resolve_address(token):
    token = token.upper()
    # Try environment variables first
    env_map = {
        "USDC": os.getenv("USDC_CONTRACT"),
        "WCTC": os.getenv("WCTC_ADDRESS"),
        "USDC_CONTRACT": os.getenv("USDC_CONTRACT"),
        "WCTC_ADDRESS": os.getenv("WCTC_ADDRESS"),
    }
    if token in env_map and env_map[token]:
        return env_map[token]
    # If already an address, return as is
    if token.startswith("0x") and len(token) == 42:
        return token
    raise ValueError(f"Unknown token/address: {token}")