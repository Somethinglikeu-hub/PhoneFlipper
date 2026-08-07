#!/data/data/com.termux/files/usr/bin/bash
# Stop PhoneFlipper backend

PROJECT_DIR="/root/PhoneFlipper"
PID_FILE="$PROJECT_DIR/phoneflipper.pid"

if [ ! -f "$PID_FILE" ]; then
    echo "ℹ️  No PID file found"
    exit 0
fi

pid=$(cat "$PID_FILE" 2>/dev/null)
if [ -z "$pid" ]; then
    echo "ℹ️  Empty PID file"
    rm -f "$PID_FILE"
    exit 0
fi

if kill -0 "$pid" 2>/dev/null; then
    echo "🛑 Stopping PhoneFlipper (PID: $pid)..."
    kill "$pid"
    sleep 2
    if kill -0 "$pid" 2>/dev/null; then
        kill -9 "$pid"
        echo "⚠️  Force killed"
    fi
    echo "✅ Stopped"
else
    echo "ℹ️  Process not running"
fi
rm -f "$PID_FILE"