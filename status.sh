#!/data/data/com.termux/files/usr/bin/bash
# Check PhoneFlipper status

PROJECT_DIR="/data/data/com.termux/files/home/PhoneFlipper"
PID_FILE="$PROJECT_DIR/phoneflipper.pid"
PGID_FILE="$PROJECT_DIR/phoneflipper.pid.pgid"
PORT=8765
HEALTH_URL="http://127.0.0.1:$PORT/health"

echo "📱 PhoneFlipper Status"
echo "====================="

# Check PID file
if [ -f "$PID_FILE" ]; then
    pid=$(cat "$PID_FILE" 2>/dev/null)
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
        echo "✅ Process: Running (PID: $pid)"
    else
        echo "⚠️  Process: PID file exists but process not running"
        pid=""
    fi
else
    echo "❌ Process: Not running (no PID file)"
    pid=""
fi

# Check health endpoint
if curl -sf --max-time 3 "$HEALTH_URL" >/dev/null 2>&1; then
    echo "✅ Health endpoint: Responding"
    # Get details
    health=$(curl -sf --max-time 3 "$HEALTH_URL" 2>/dev/null)
    echo "   $health" | jq -r '"   Version: \(.version), Uptime: \(.uptime_seconds | floor)s, Capabilities cached: \(.capabilities_cached)"' 2>/dev/null || echo "   $health"
else
    echo "❌ Health endpoint: Not responding"
fi

# Check port
if command -v ss &>/dev/null && ss -ltn | grep -q ":$PORT "; then
    echo "✅ Port $PORT: Listening"
elif command -v netstat &>/dev/null && netstat -ltn 2>/dev/null | grep -q ":$PORT "; then
    echo "✅ Port $PORT: Listening"
else
    echo "❌ Port $PORT: Not listening"
fi

# Check directories
echo ""
echo "📁 Directories:"
[ -d "$PROJECT_DIR/data" ] && echo "   ✅ Data: $PROJECT_DIR/data" || echo "   ❌ Data: Missing"
[ -d "$PROJECT_DIR/logs" ] && echo "   ✅ Logs: $PROJECT_DIR/logs" || echo "   ❌ Logs: Missing"
[ -d "$PROJECT_DIR/.venv" ] && echo "   ✅ Venv: $PROJECT_DIR/.venv" || echo "   ❌ Venv: Missing"
[ -d "$PROJECT_DIR/backend/frontend/dist" ] && echo "   ✅ Frontend: Built" || echo "   ❌ Frontend: Not built"

# Check shortcuts
echo ""
echo "🔗 Termux:Widget Shortcuts:"
[ -f "$HOME/.shortcuts/PhoneFlipper.sh" ] && echo "   ✅ Main: ~/.shortcuts/PhoneFlipper.sh" || echo "   ❌ Main: Missing"
[ -x "$HOME/.shortcuts/PhoneFlipper.sh" ] && echo "   ✅ Main: Executable" || echo "   ❌ Main: Not executable"
[ -f "$HOME/.shortcuts/tasks/PhoneFlipper.sh" ] && echo "   ✅ Task: ~/.shortcuts/tasks/PhoneFlipper.sh" || echo "   ❌ Task: Missing"
