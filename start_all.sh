#!/bin/bash
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# --- AGENT CONFIGURATION ---
# Set these to control agent behavior from the shell
export AGENT_MODE="BALANCED"     # Options: ACCURATE, ECONOMY, BALANCED
export AGENT_MIN_ACCURACY=10   # Equivalent to minScore/threshold
export AGENT_MAX_COST=0.4     # Max USDC to spend per cycle

echo "🚀 STARTING ALPHA CONSUMER (EXPERT MODE)"
echo "------------------------------------------------"


# 1. Cleanup
echo "🧹 Cleaning up..."
rm -f agent/override_state.json
pkill -f "python3.*agent"
pkill -f "node.*server"
pkill -f "node.*provider.js"
pkill -f "node.*registry.js"
pkill -f "next-server"
lsof -ti:8080 | xargs kill -9 2>/dev/null
lsof -ti:3050 | xargs kill -9 2>/dev/null
lsof -ti:3999 | xargs kill -9 2>/dev/null
# DO NOT kill ports 4000-4047, these are managed by Docker Compose
# Check if Docker is running before trying to use it
if docker info >/dev/null 2>&1; then
    echo "   ✅ Docker is running, managing containers..."
    docker compose -f "$SCRIPT_DIR/docker-compose.nodes.yml" down 2>/dev/null || true
    docker compose -f "$SCRIPT_DIR/docker-compose.nodes.yml" up -d 2>/dev/null || true
else
    echo "   ⚠️  Docker is not running, skipping container management..."
fi
sleep 2


# 2. Start Registry/Discovery Service
echo "📒 Starting Registry/Discovery Service..."


echo "📡 Starting Demo Node Providers..."
node server/start_demo_providers.js &
DEMO_PROVIDERS_PID=$!
echo "   ✅ Demo Providers Launched (PID: $DEMO_PROVIDERS_PID)"
echo "🌐 Provider Microservices are now handled by start_demo_providers.js."
# 5. Setup Database
echo "🗄️  Setting up Database..."
cd "$SCRIPT_DIR/frontend"
DB_PATH="$SCRIPT_DIR/agent/agent_state.db"
export DATABASE_URL="file:$DB_PATH"
npx prisma db push --accept-data-loss
npx prisma db seed



# 6. Start Backend API (agent/api.py)
echo "🔌 Starting Backend API (agent/api.py) if not already running..."
if ! lsof -i:8080 | grep LISTEN; then
        # Ensure venv exists and activate from agent dir
        if [ ! -d "$SCRIPT_DIR/agent/venv" ]; then python3 -m venv "$SCRIPT_DIR/agent/venv"; fi
        source "$SCRIPT_DIR/agent/venv/bin/activate"
        pip install -r "$SCRIPT_DIR/agent/requirements.txt"
        export DATABASE_URL="file:$DB_PATH"
        export PYTHONUNBUFFERED=1
        cd "$SCRIPT_DIR"
        uvicorn agent.api:app --host 0.0.0.0 --port 8080 --reload &
        AGENT_API_PID=$!
        echo "   ✅ Backend API started (PID: $AGENT_API_PID)"
        sleep 5
else
        echo "   ⚠️  Backend API already running on port 8080. Skipping start."
fi



# 7. Ensure Liquidity and Funds
cd "$SCRIPT_DIR/contract"
echo "🔍 Checking and adding liquidity if needed..."
LIQUIDITY_OUTPUT=$(python3 check_and_add_liquidity.py 2>&1)
echo "$LIQUIDITY_OUTPUT"

if echo "$LIQUIDITY_OUTPUT" | grep -q "Insufficient balance"; then
    echo "💸 Insufficient funds detected. Minting USDC and WCTC..."
    python3 mint_usdc.py
    python3 mint_wctc.py
    echo "🔁 Re-running liquidity check after minting..."
    python3 check_and_add_liquidity.py
fi

if echo "$LIQUIDITY_OUTPUT" | grep -q "Pair does NOT exist"; then
    echo "💧 Pair does not exist. Attempting to create and add liquidity..."
    python3 check_and_add_liquidity.py
fi

cd "$SCRIPT_DIR"

# 8. Start Frontend
echo "🖥️  Starting Frontend..."
export DATABASE_URL="file:$DB_PATH"
cd "$SCRIPT_DIR/frontend"
pnpm run dev &
FRONTEND_PID=$!
cd "$SCRIPT_DIR"
echo "   ✅ Frontend PID: $FRONTEND_PID"
echo "   ⏳ Waiting 15s for Frontend to boot..."
sleep 15



echo "✅ System Online. Watch terminal for '🤖 EXPERT AGENT ANALYSIS'..."
trap "kill $SERVER_PID $FRONTEND_PID $AGENT_PID $REGISTRY_PID $DEMO_PROVIDERS_PID; pkill -f provider.js; exit" SIGINT SIGTERM
wait