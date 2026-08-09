#!/data/data/com.termux/files/usr/bin/bash
# Start PhoneFlipper backend - robust version with process group management

PROJECT_DIR="/data/data/com.termux/files/home/PhoneFlipper"
BACKEND_DIR="$PROJECT_DIR/backend"
VENV_DIR="$PROJECT_DIR/.venv"
PID_FILE="$PROJECT_DIR/phoneflipper.pid"
PGID_FILE="$PROJECT_DIR/phoneflipper.pid.pgid"
LOG_DIR="$PROJECT_DIR/logs"
PORT=8765

mkdir -p "$LOG_DIR"

# Kill any existing process on our port FIRST (handles orphans from previous runs)
existing_port_pid=$(ss -tlnp 2>/dev/null | grep ":$PORT " | awk '{print $NF}' | cut -d= -f2 | cut -d, -f1 | head -1)
if [ -n "$existing_port_pid" ] && [ "$existing_port_pid" != "-" ]; then
    echo "⚠️  Port $PORT occupied by PID $existing_port_pid - killing..."
    kill -TERM "$existing_port_pid" 2>/dev/null
    sleep 1
    if kill -0 "$existing_port_pid" 2>/dev/null; then
        kill -KILL "$existing_port_pid" 2>/dev/null
    fi
fi

# Check PID file
if [ -f "$PID_FILE" ]; then
    pid=$(cat "$PID_FILE" 2>/dev/null)
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
        # Verify it's actually our uvicorn process
        if ps -p "$pid" -o cmd= 2>/dev/null | grep -q "uvicorn main:app"; then
            echo "✅ Already running (PID: $pid)"
            exit 0
        fi
    fi
    rm -f "$PID_FILE" "$PGID_FILE"
fi

echo "🚀 Starting PhoneFlipper backend..."
cd "$BACKEND_DIR"

# Start in a new process group so we can kill the whole group later
setsid "$VENV_DIR/bin/python" -m uvicorn main:app --host 127.0.0.1 --port "$PORT" \
    >> "$LOG_DIR/phoneflipper.log" 2>&1 &
pid=$!
# Get the process group ID (same as PID for setsid)
pgid=$pid
echo "$pid" > "$PID_FILE"
echo "$pgid" > "$PGID_FILE"

# Wait for health
attempts=0
while [ $attempts -lt 30 ]; do
    if curl -sf --max-time 2 "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
        echo "✅ Backend started (PID: $pid, PGID: $pgid)"
        echo "🌐 UI: http://127.0.0.1:$PORT"
        exit 0
    fi
    sleep 1
    attempts=$((attempts + 1))
done

echo "❌ Failed to start - check logs: $LOG_DIR/phoneflipper.log"
# Cleanup on failure
if [ -f "$PGID_FILE" ]; then
    pgid=$(cat "$PGID_FILE" 2>/dev/null)
    if [ -n "$pgid" ]; then
        kill -TERM -"$pgid" 2>/dev/null
    fi
fi
rm -f "$PID_FILE" "$PGID_FILE"
exit 1
