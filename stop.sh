#!/data/data/com.termux/files/usr/bin/bash
# Stop PhoneFlipper backend - robust version with process group cleanup

PROJECT_DIR="/data/data/com.termux/files/home/PhoneFlipper"
PID_FILE="$PROJECT_DIR/phoneflipper.pid"
PGID_FILE="$PROJECT_DIR/phoneflipper.pid.pgid"

# Try to kill by process group first (most thorough)
if [ -f "$PGID_FILE" ]; then
    pgid=$(cat "$PGID_FILE" 2>/dev/null)
    if [ -n "$pgid" ] && [ "$pgid" -gt 0 ] 2>/dev/null; then
        echo "🛑 Stopping PhoneFlipper process group (PGID: $pgid)..."
        kill -TERM -"$pgid" 2>/dev/null
        sleep 2
        if kill -0 -"$pgid" 2>/dev/null; then
            kill -KILL -"$pgid" 2>/dev/null
            echo "⚠️  Force killed process group"
        fi
        echo "✅ Stopped"
    fi
fi

# Fallback to PID file
if [ -f "$PID_FILE" ]; then
    pid=$(cat "$PID_FILE" 2>/dev/null)
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
        echo "🛑 Stopping PhoneFlipper (PID: $pid)..."
        kill -TERM "$pid"
        sleep 2
        if kill -0 "$pid" 2>/dev/null; then
            kill -KILL "$pid"
            echo "⚠️  Force killed"
        fi
        echo "✅ Stopped"
    else
        echo "ℹ️  Process not running"
    fi
else
    echo "ℹ️  No PID file found"
fi

# Cleanup
rm -f "$PID_FILE" "$PGID_FILE"

# Also clear port if something else grabbed it
PORT=8765
existing_port_pid=$(ss -tlnp 2>/dev/null | grep ":$PORT " | awk '{print $NF}' | cut -d= -f2 | cut -d, -f1 | head -1)
if [ -n "$existing_port_pid" ] && [ "$existing_port_pid" != "-" ]; then
    echo "⚠️  Port $PORT still occupied by PID $existing_port_pid - killing..."
    kill -TERM "$existing_port_pid" 2>/dev/null
    sleep 1
    if kill -0 "$existing_port_pid" 2>/dev/null; then
        kill -KILL "$existing_port_pid" 2>/dev/null
    fi
fi
