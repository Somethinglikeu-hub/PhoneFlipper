#!/data/data/com.termux/files/usr/bin/bash
# PhoneFlipper Installer
# Run this once to set up the project

set -euo pipefail

PROJECT_DIR="/root/PhoneFlipper"
BACKEND_DIR="$PROJECT_DIR/backend"
FRONTEND_DIR="$PROJECT_DIR/frontend"
VENV_DIR="$PROJECT_DIR/.venv"
PID_FILE="$PROJECT_DIR/phoneflipper.pid"
LOG_DIR="$PROJECT_DIR/logs"
DATA_DIR="$PROJECT_DIR/data"

echo "📱 PhoneFlipper Installer"
echo "========================="
echo "Project directory: $PROJECT_DIR"
echo ""

# Check Termux environment
if [ ! -d "/data/data/com.termux" ]; then
    echo "⚠️  Warning: Not running in Termux environment"
    echo "   This installer is designed for Termux on Android"
fi

# Create directories
echo "📁 Creating directories..."
mkdir -p "$LOG_DIR" "$DATA_DIR" "$PROJECT_DIR/.shortcuts" "$PROJECT_DIR/.shortcuts/tasks"

# Install system packages
echo "📦 Installing Termux packages..."
PACKAGES=(
    python3
    python3-pip
    nodejs
    npm
    termux-api
    android-tools
    iproute2
    net-tools
    iputils
    dnsutils
    curl
    wget
    bluez
    usbutils
    nmap
    openssl
    jq
)

for pkg in "${PACKAGES[@]}"; do
    if ! command -v "$pkg" &>/dev/null && ! pkg list-installed 2>/dev/null | grep -q "^$pkg/"; then
        echo "  Installing $pkg..."
        pkg install -y "$pkg" 2>/dev/null || echo "  ⚠️  Failed to install $pkg (may already be installed or unavailable)"
    else
        echo "  ✓ $pkg already available"
    fi
done

# Python virtual environment
echo "🐍 Setting up Python virtual environment..."
if [ ! -d "$VENV_DIR" ]; then
    python3 -m venv "$VENV_DIR"
    echo "  Created virtual environment at $VENV_DIR"
fi

# Upgrade pip and install Python dependencies
echo "📥 Installing Python dependencies..."
"$VENV_DIR/bin/pip" install --upgrade pip
"$VENV_DIR/bin/pip" install -r "$BACKEND_DIR/requirements.txt"

# Install Node.js dependencies and build frontend
echo "📦 Installing Node.js dependencies..."
cd "$FRONTEND_DIR"
if [ -f "package.json" ]; then
    npm install
    echo "🔨 Building frontend..."
    npm run build
    echo "  ✓ Frontend built to $BACKEND_DIR/frontend/dist"
else
    echo "  ⚠️  No package.json found in frontend"
fi

# Create Termux:Widget shortcuts
echo "🔗 Creating Termux:Widget shortcuts..."
SHORTCUTS_DIR="$HOME/.shortcuts"
TASKS_DIR="$HOME/.shortcuts/tasks"
mkdir -p "$SHORTCUTS_DIR" "$TASKS_DIR"

# Main launcher shortcut
cat > "$SHORTCUTS_DIR/PhoneFlipper.sh" << 'EOF'
#!/data/data/com.termux/files/usr/bin/bash
# PhoneFlipper Launcher - Termux:Widget shortcut
# Starts backend if needed and opens the PWA

PROJECT_DIR="/root/PhoneFlipper"
BACKEND_DIR="$PROJECT_DIR/backend"
VENV_DIR="$PROJECT_DIR/.venv"
PID_FILE="$PROJECT_DIR/phoneflipper.pid"
LOG_DIR="$PROJECT_DIR/logs"
PORT=8765
HEALTH_URL="http://127.0.0.1:$PORT/health"

# Ensure runtime directories
mkdir -p "$LOG_DIR"

# Function to check if backend is running
check_backend() {
    if [ -f "$PID_FILE" ]; then
        local pid=$(cat "$PID_FILE" 2>/dev/null)
        if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
            # Check health endpoint
            if curl -sf --max-time 3 "$HEALTH_URL" >/dev/null 2>&1; then
                echo "$pid"
                return 0
            fi
        fi
        # Stale PID file
        rm -f "$PID_FILE"
    fi
    return 1
}

# Function to start backend
start_backend() {
    echo "Starting PhoneFlipper backend..."
    cd "$BACKEND_DIR"
    nohup "$VENV_DIR/bin/python" -m uvicorn main:app --host 127.0.0.1 --port "$PORT" \
        >> "$LOG_DIR/phoneflipper.log" 2>&1 &
    local pid=$!
    echo "$pid" > "$PID_FILE"
    
    # Wait for health endpoint
    local attempts=0
    while [ $attempts -lt 30 ]; do
        if curl -sf --max-time 2 "$HEALTH_URL" >/dev/null 2>&1; then
            echo "Backend started (PID: $pid)"
            return 0
        fi
        sleep 1
        attempts=$((attempts + 1))
    done
    
    echo "❌ Backend failed to start within 30 seconds"
    echo "Check logs: $LOG_DIR/phoneflipper.log"
    return 1
}

# Main logic
echo "📱 PhoneFlipper Launcher"

# Check if backend is already running
existing_pid=$(check_backend)
if [ $? -eq 0 ]; then
    echo "✅ Backend already running (PID: $existing_pid)"
else
    echo "🚀 Starting backend..."
    if ! start_backend; then
        echo "Failed to start backend"
        exit 1
    fi
fi

# Open the PWA
echo "🌐 Opening PhoneFlipper UI..."
if command -v termux-open-url &>/dev/null; then
    termux-open-url "http://127.0.0.1:$PORT"
else
    echo "⚠️  termux-open-url not available (Termux:API needed)"
    echo "   Open http://127.0.0.1:$PORT manually in your browser"
fi

echo "✅ PhoneFlipper is ready!"
EOF

chmod +x "$SHORTCUTS_DIR/PhoneFlipper.sh"

# Background task shortcut (for Termux:Widget background execution)
cat > "$TASKS_DIR/PhoneFlipper.sh" << 'EOF'
#!/data/data/com.termux/files/usr/bin/bash
# PhoneFlipper Background Task - Termux:Widget background shortcut
# Starts backend in background without opening UI

PROJECT_DIR="/root/PhoneFlipper"
BACKEND_DIR="$PROJECT_DIR/backend"
VENV_DIR="$PROJECT_DIR/.venv"
PID_FILE="$PROJECT_DIR/phoneflipper.pid"
LOG_DIR="$PROJECT_DIR/logs"
PORT=8765
HEALTH_URL="http://127.0.0.1:$PORT/health"

mkdir -p "$LOG_DIR"

# Check if already running
if [ -f "$PID_FILE" ]; then
    pid=$(cat "$PID_FILE" 2>/dev/null)
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
        if curl -sf --max-time 3 "$HEALTH_URL" >/dev/null 2>&1; then
            echo "Already running (PID: $pid)"
            exit 0
        fi
    fi
    rm -f "$PID_FILE"
fi

# Start backend
cd "$BACKEND_DIR"
nohup "$VENV_DIR/bin/python" -m uvicorn main:app --host 127.0.0.1 --port "$PORT" \
    >> "$LOG_DIR/phoneflipper.log" 2>&1 &
pid=$!
echo "$pid" > "$PID_FILE"

# Wait for health
attempts=0
while [ $attempts -lt 30 ]; do
    if curl -sf --max-time 2 "$HEALTH_URL" >/dev/null 2>&1; then
        echo "Started (PID: $pid)"
        exit 0
    fi
    sleep 1
    attempts=$((attempts + 1))
done

echo "Failed to start"
exit 1
EOF

chmod +x "$TASKS_DIR/PhoneFlipper.sh"

echo "  ✓ Created $SHORTCUTS_DIR/PhoneFlipper.sh"
echo "  ✓ Created $TASKS_DIR/PhoneFlipper.sh"

# Create management scripts
echo "📝 Creating management scripts..."

cat > "$PROJECT_DIR/start.sh" << 'EOF'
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
EOF

cat > "$PROJECT_DIR/stop.sh" << 'EOF'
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
EOF

cat > "$PROJECT_DIR/restart.sh" << 'EOF'
#!/data/data/com.termux/files/usr/bin/bash
# Restart PhoneFlipper backend

"$PROJECT_DIR/stop.sh"
sleep 1
"$PROJECT_DIR/start.sh"
EOF

cat > "$PROJECT_DIR/status.sh" << 'EOF'
#!/data/data/com.termux/files/usr/bin/bash
# Check PhoneFlipper status

PROJECT_DIR="/root/PhoneFlipper"
PID_FILE="$PROJECT_DIR/phoneflipper.pid"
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
EOF

cat > "$PROJECT_DIR/doctor.sh" << 'EOF'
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
echo "  Architecture: $(termux-info | grep 'Packages CPU architecture:' | cut -d' ' f4-)"
echo "  Kernel: $(uname -r)"
echo "  Device: $(termux-info | grep 'Device manufacturer:' | cut -d' ' f3-) $(termux-info | grep 'Device model:' | cut -d' ' f3-)"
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
    echo "   $health" | jq -r '"   Version: \(.version), Uptime: \(.uptime_seconds | floor)s"' 2>/dev/null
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
    echo "$caps" | jq -r '.[] | "  \(.module): \(.status) - \(.message)"' 2>/dev/null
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
EOF

chmod +x "$PROJECT_DIR"/*.sh

echo "  ✓ Created start.sh, stop.sh, restart.sh, status.sh, doctor.sh"

# Create phoneflipper command in PATH
echo "🔧 Creating phoneflipper command..."
BIN_DIR="$HOME/.local/bin"
mkdir -p "$BIN_DIR"
cat > "$BIN_DIR/phoneflipper" << 'EOF'
#!/data/data/com.termux/files/usr/bin/bash
# PhoneFlipper CLI wrapper

PROJECT_DIR="/root/PhoneFlipper"

case "${1:-}" in
    start)
        exec "$PROJECT_DIR/start.sh"
        ;;
    stop)
        exec "$PROJECT_DIR/stop.sh"
        ;;
    restart)
        exec "$PROJECT_DIR/restart.sh"
        ;;
    status)
        exec "$PROJECT_DIR/status.sh"
        ;;
    doctor)
        exec "$PROJECT_DIR/doctor.sh"
        ;;
    install)
        exec "$PROJECT_DIR/install.sh"
        ;;
    logs)
        tail -f "$PROJECT_DIR/logs/phoneflipper.log"
        ;;
    open)
        if command -v termux-open-url &>/dev/null; then
            termux-open-url "http://127.0.0.1:8765"
        else
            echo "Open http://127.0.0.1:8765 in your browser"
        fi
        ;;
    *)
        echo "PhoneFlipper - Mobile security/diagnostics toolkit"
        echo ""
        echo "Usage: phoneflipper <command>"
        echo ""
        echo "Commands:"
        echo "  start     - Start the backend"
        echo "  stop      - Stop the backend"
        echo "  restart   - Restart the backend"
        echo "  status    - Check backend status"
        echo "  doctor    - Run diagnostics"
        echo "  install   - Run installer"
        echo "  logs      - Follow backend logs"
        echo "  open      - Open UI in browser"
        ;;
esac
EOF

chmod +x "$BIN_DIR/phoneflipper"

# Add to PATH if not already
if ! echo "$PATH" | grep -q "$BIN_DIR"; then
    echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.bashrc"
    echo "  Added $BIN_DIR to PATH in ~/.bashrc"
fi

echo "  ✓ Created phoneflipper command at $BIN_DIR/phoneflipper"

# Final verification
echo ""
echo "🔍 Verifying installation..."
"$PROJECT_DIR/doctor.sh" 2>&1 | head -50

echo ""
echo "✅ Installation complete!"
echo ""
echo "📋 Next steps:"
echo "  1. Run 'phoneflipper start' or './start.sh' to start the backend"
echo "  2. Open http://127.0.0.1:8765 in your browser"
echo "  3. Add Termux:Widget to your home screen (if not already)"
echo "  4. Tap the PhoneFlipper widget to launch"
echo ""
echo "🔧 Commands:"
echo "  phoneflipper start|stop|restart|status|doctor|logs|open"
echo "  ./start.sh ./stop.sh ./restart.sh ./status.sh ./doctor.sh"
echo ""
echo "📁 Project: $PROJECT_DIR"
echo "🌐 Backend: http://127.0.0.1:8765"
echo "🔗 Widget: ~/.shortcuts/PhoneFlipper.sh"
EOF

chmod +x /root/PhoneFlipper/install.sh