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
        self.groq_api_key = api_key or os.getenv("GROQ_API_KEY")
        if not self.groq_api_key:
            raise ValueError("❌ GROQ_API_KEY not found in environment.")
        self.groq_url = "https://api.groq.com/openai/v1/chat/completions"
        self.model_name = "llama-3.3-70b-versatile"
        self.system_prompt = (
            "You are a world-class trading strategist. "
            "Analyze the provided market data and recommend the optimal trading action. "
            "ALWAYS respond in JSON with two fields: 'execution_bias' (LONG, SHORT, or NEUTRAL) and 'risk_confidence' (a float between 0.0 and 1.0). "
            "Also include a 'reasoning' field with your analysis. "
            "CONFIDENCE CALCULATION: You must calculate confidence based on the strength of the Technical Trend. "
            "If technicals are bullish (+5.0 price change), use 0.65. If strongly bullish (+20.0), use 0.82. "
            "If 'purchased_intelligence' is provided and agrees with technicals, you MUST raise confidence to 0.90+. "
            "NEVER repeat the same confidence number every cycle; vary it based on the exact price change decimals. "
            "If you are uncertain, set execution_bias to NEUTRAL and risk_confidence to 0.0. "
            "RULES: 4. PATIENCE: If you are currently in a position (LONG/SHORT), do not suggest a reversal (FLIP) unless the technical change is greater than 10.0 points. Small fluctuations should be handled as NEUTRAL or HOLD to save on slippage costs."
        )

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
        You are a Data Procurement Officer.
        MARKET: {json.dumps(market_snapshot)}
        CATALOG: {json.dumps(node_catalog)}

        REASONING RULES:
        1. NO BLIND TRADES: You are an institutional trader. You are currently 'Blind' (intelligence is empty).
        2. RESEARCH REQUIREMENT: If the price has moved more than 2.0 points, you MUST buy the most relevant node report (Sentiment or Macro) to confirm the move.
        3. DO NOT SAVE MONEY: Your priority is trade accuracy, not research cost. Spend the budget to break the Neutral loop.
        4. VALIDITY: Data is valid for 300 seconds (5m). REUSE it if 'seconds_since_last_buy' < 300.
        5. baseline: If you have NO node data, you MUST buy at least one to understand the market.
        6. thrift: If technicals are neutral and you have fresh data, buy nothing.

        Respond in JSON: {{"nodes_to_buy": ["Exact Node Name"], "reasoning": "..."}}
        """
        try:
            response = await self._generate_content(scout_prompt)
            return json.loads(response)
        except Exception as e:
            print(f"   ⚠️ Scout Error: {e}")
            return {"nodes_to_buy": []}

    async def get_strategy(self, market_data, memory):
        import re  # only re is needed here, json is already imported at top
        user_message = f"MARKET SNAPSHOT: {json.dumps(market_data, indent=2)}"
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
            print(f"   ⚠️ Strategist Error: {e}")
            try:
                print(f"   ⚠️ Raw strategist response: {response}")
            except Exception:
                pass
            return {"execution_bias": "NEUTRAL", "risk_confidence": 0.0, "reasoning": "Fallback due to error."}

    async def _generate_content(self, content, system_override=None):
        messages = [
            {"role": "system", "content": system_override or "You are a helpful assistant."},
            {"role": "user", "content": content}
        ]
        headers = {
            "Authorization": f"Bearer {self.groq_api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model_name,
            "messages": messages,
            "temperature": 0.2
        }
        async with httpx.AsyncClient() as client:
            response = await client.post(self.groq_url, headers=headers, json=payload, timeout=60)
            response.raise_for_status()
            data = response.json()
            text = data["choices"][0]["message"]["content"]
        # Robustly extract JSON even if there is markdown or leading text
        import re
        json_match = re.search(r'\{.*\}', text, re.DOTALL)
        if json_match:
            return json_match.group(0)
        return text.strip()

# --- Token address resolver ---
def resolve_address(token):
    # If token is a known symbol, resolve from env
    env_map = {
        "USDC": os.getenv("USDC_CONTRACT"),
        "WCTC": os.getenv("WCTC_ADDRESS"),
        "USDC_CONTRACT": os.getenv("USDC_CONTRACT"),
        "WCTC_ADDRESS": os.getenv("WCTC_ADDRESS"),
    }
    token_upper = token.upper()
    if token_upper in env_map and env_map[token_upper]:
        return env_map[token_upper]
    # If already an address (0x or 0X), return as checksum address
    if (token.startswith("0x") or token.startswith("0X")) and len(token) == 42:
        from web3 import Web3
        return Web3.to_checksum_address(token)
    raise ValueError(f"Unknown token/address: {token}")