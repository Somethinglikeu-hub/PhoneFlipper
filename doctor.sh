#!/data/data/com.termux/files/usr/bin/bash
# PhoneFlipper Doctor - Comprehensive diagnostics

PROJECT_DIR="/root/PhoneFlipper"
BACKEND_DIR="$PROJECT_DIR/backend"
VENV_DIR="$PROJECT_DIR/.venv"
PID_FILE="$PROJECT_DIR/phoneflipper.pid"
LOG_DIR="$PROJECT_DIR/logs"
PORT=8765

echo "🏥 PhoneFlipper Doctor"
echo "======================"
echo ""

# Termux version
echo "📱 Termux Environment:"
echo "  Termux version: $(termux-info | grep 'termux-tools version:' | cut -d' ' -f3-)"
echo "  Android version: $(termux-info | grep 'Android version:' | cut -d' ' -f3-)"
echo "  Architecture: $(termux-info | grep 'Packages CPU architecture:' | cut -d' ' -f4-)"
echo "  Kernel: $(uname -r)"
echo "  Device: $(termux-info | grep 'Device manufacturer:' | cut -d' ' -f3-) $(termux-info | grep 'Device model:' | cut -d' ' -f3-)"
echo ""

# Termux:API
echo "🔌 Termux:API Availability:"
API_COMMANDS=(
    "termux-api-start"
    "termux-battery-status"
    "termux-clipboard-get"
    "termux-wifi-scaninfo"
    "termux-bluetooth-scan"
    "termux-nfc"
    "termux-sensor"
    "termux-usb"
    "termux-infrared-transmit"
    "termux-open-url"
    "termux-notification"
    "termux-camera-photo"
)
for cmd in "${API_COMMANDS[@]}"; do
    if command -v "$cmd" &>/dev/null; then
        echo "  ✅ $cmd"
    else
        echo "  ❌ $cmd"
    fi
done
echo ""

# Required binaries
echo "🛠️  Required Binaries:"
BINARIES=("python3" "node" "npm" "adb" "ip" "ping" "curl" "wget" "jq" "nmap" "openssl" "lsusb" "bluetoothctl" "ss")
for bin in "${BINARIES[@]}"; do
    if command -v "$bin" &>/dev/null; then
        version=$("$bin" --version 2>&1 | head -1 | cut -d' ' -f1-3)
        echo "  ✅ $bin ($version)"
    else
        echo "  ❌ $bin"
    fi
done
echo ""

# Python environment
echo "🐍 Python Environment:"
if [ -d "$VENV_DIR" ]; then
    echo "  ✅ Virtual environment: $VENV_DIR"
    "$VENV_DIR/bin/python" -c "import fastapi, uvicorn, pydantic, httpx, psutil, qrcode, PIL; print('  ✅ All Python packages installed')" 2>/dev/null || echo "  ❌ Some Python packages missing"
else
    echo "  ❌ Virtual environment not found"
fi
echo ""

# Project structure
echo "📁 Project Structure:"
DIRS=("$BACKEND_DIR" "$BACKEND_DIR/modules" "$PROJECT_DIR/frontend" "$PROJECT_DIR/data" "$PROJECT_DIR/logs" "$PROJECT_DIR/.venv")
for dir in "${DIRS[@]}"; do
    [ -d "$dir" ] && echo "  ✅ $dir" || echo "  ❌ $dir"
done
FILES=("$BACKEND_DIR/main.py" "$BACKEND_DIR/requirements.txt" "$PROJECT_DIR/frontend/index.html" "$PROJECT_DIR/frontend/vite.config.js")
for file in "${FILES[@]}"; do
    [ -f "$file" ] && echo "  ✅ $file" || echo "  ❌ $file"
done
echo ""

# Backend health
echo "🏥 Backend Health:"
if [ -f "$PID_FILE" ]; then
    pid=$(cat "$PID_FILE" 2>/dev/null)
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
        echo "  ✅ Process running (PID: $pid)"
    else
        echo "  ⚠️  PID file exists but process dead"
    fi
else
    echo "  ❌ No PID file"
fi

if curl -sf --max-time 3 "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
    health=$(curl -sf --max-time 3 "http://127.0.0.1:$PORT/health" 2>/dev/null)
    echo "  ✅ Health endpoint responding"
    echo "$health" | python3 -c "import sys, json; d=json.load(sys.stdin); print(f'   Version: {d[\"version\"]}, Uptime: {d[\"uptime_seconds\"]:.0f}s')" 2>/dev/null
else
    echo "  ❌ Health endpoint not responding"
fi

# Port check
if command -v ss &>/dev/null && ss -ltn | grep -q ":$PORT "; then
    echo "  ✅ Port $PORT listening"
else
    echo "  ❌ Port $PORT not listening"
fi
echo ""

# Capability detection
echo "🔍 Capability Detection (via backend):"
if curl -sf --max-time 5 "http://127.0.0.1:$PORT/api/capabilities" >/dev/null 2>&1; then
    caps=$(curl -sf --max-time 5 "http://127.0.0.1:$PORT/api/capabilities" 2>/dev/null)
    echo "$caps" | python3 -c "import sys, json; [print(f'  {c[\"module\"]}: {c[\"status\"]} - {c[\"message\"]}') for c in json.load(sys.stdin)]" 2>/dev/null
else
    echo "  ⚠️  Backend not running - run ./start.sh first"
fi
echo ""

# Termux:Widget
echo "🔗 Termux:Widget Integration:"
[ -d "$HOME/.shortcuts" ] && echo "  ✅ ~/.shortcuts exists" || echo "  ❌ ~/.shortcuts missing"
[ -d "$HOME/.shortcuts/tasks" ] && echo "  ✅ ~/.shortcuts/tasks exists" || echo "  ❌ ~/.shortcuts/tasks missing"
[ -f "$HOME/.shortcuts/PhoneFlipper.sh" ] && echo "  ✅ Main shortcut exists" || echo "  ❌ Main shortcut missing"
[ -x "$HOME/.shortcuts/PhoneFlipper.sh" ] && echo "  ✅ Main shortcut executable" || echo "  ❌ Main shortcut not executable"
[ -f "$HOME/.shortcuts/tasks/PhoneFlipper.sh" ] && echo "  ✅ Background task shortcut exists" || echo "  ❌ Background task shortcut missing"
echo ""

# Android permissions (what we can detect)
echo "📱 Android Permissions (detected):"
# Check if we can access sensors
if command -v termux-sensor &>/dev/null; then
    termux-sensor -l 2>/dev/null | head -1 | grep -q '\[' && echo "  ✅ Sensors: Accessible" || echo "  ⚠️  Sensors: Command works but no sensors listed"
else
    echo "  ❌ Sensors: termux-sensor not available"
fi

# Check Bluetooth
if command -v termux-bluetooth-scan &>/dev/null; then
    echo "  ✅ Bluetooth: Termux:API available"
else
    echo "  ❌ Bluetooth: termux-bluetooth-scan not available"
fi

# Check NFC
if command -v termux-nfc &>/dev/null; then
    echo "  ✅ NFC: Termux:API available"
else
    echo "  ❌ NFC: termux-nfc not available"
fi

# Check IR
if command -v termux-infrared-transmit &>/dev/null; then
    echo "  ✅ IR: Termux:API available"
else
    echo "  ❌ IR: termux-infrared-transmit not available"
fi

# Check USB
if command -v termux-usb &>/dev/null; then
    echo "  ✅ USB: Termux:API available"
else
    echo "  ❌ USB: termux-usb not available"
fi

# Check clipboard
if command -v termux-clipboard-get &>/dev/null && command -v termux-clipboard-set &>/dev/null; then
    echo "  ✅ Clipboard: Termux:API available"
else
    echo "  ❌ Clipboard: Termux:API not available"
fi

# Check WiFi
if command -v termux-wifi-scaninfo &>/dev/null; then
    echo "  ✅ WiFi Scan: Termux:API available"
else
    echo "  ❌ WiFi Scan: termux-wifi-scaninfo not available"
fi
echo ""

# Logs
echo "📋 Recent Logs:"
if [ -f "$LOG_DIR/phoneflipper.log" ]; then
    tail -20 "$LOG_DIR/phoneflipper.log"
else
    echo "  No log file found"
fi
echo ""

echo "✅ Doctor check complete"