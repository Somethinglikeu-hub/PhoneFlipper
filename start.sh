#!/data/data/com.termux/files/usr/bin/bash
# Start PhoneFlipper backend

PROJECT_DIR="/root/PhoneFlipper"
BACKEND_DIR="$PROJECT_DIR/backend"
VENV_DIR="$PROJECT_DIR/.venv"
PID_FILE="$PROJECT_DIR/phoneflipper.pid"
LOG_DIR="$PROJECT_DIR/logs"
PORT=8765

mkdir -p "$LOG_DIR"

if [ -f "$PID_FILE" ]; then
    pid=$(cat "$PID_FILE" 2>/dev/null)
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
        echo "✅ Already running (PID: $pid)"
        exit 0
    fi
    rm -f "$PID_FILE"
fi

echo "🚀 Starting PhoneFlipper backend..."
cd "$BACKEND_DIR"
nohup "$VENV_DIR/bin/python" -m uvicorn main:app --host 127.0.0.1 --port "$PORT" \
    >> "$LOG_DIR/phoneflipper.log" 2>&1 &
pid=$!
echo "$pid" > "$PID_FILE"

# Wait for health
attempts=0
while [ $attempts -lt 30 ]; do
    if curl -sf --max-time 2 "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
        echo "✅ Backend started (PID: $pid)"
        echo "🌐 UI: http://127.0.0.1:$PORT"
        exit 0
    fi
    sleep 1
    attempts=$((attempts + 1))
done

echo "❌ Failed to start - check logs: $LOG_DIR/phoneflipper.log"
exit 1