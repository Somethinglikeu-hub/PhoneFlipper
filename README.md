# PhoneFlipper

A Termux-first, local-only mobile security/diagnostics toolkit inspired by Flipper Zero. Built for your own devices, networks, and authorized security testing.

## Features

- **Network Discovery**: Wi-Fi/LAN device scanning, safe TCP port scanning, DNS/TLS/HTTP header inspection
- **Bluetooth/BLE**: Device scanning and information gathering
- **NFC**: Tag reading and inspection via Termux:API
- **Infrared**: IR transmit/remote support (if hardware permits)
- **USB/OTG**: Device inspection and enumeration
- **ADB**: Device diagnostics and shell access
- **Sensors**: Android sensor listing and reading
- **QR Codes**: Generation and scanning utilities
- **Clipboard**: Text get/set via Termux:API
- **Storage**: Saved devices, scan history, JSON/HTML reports
- **Capabilities**: Runtime detection with clear status labels

## Architecture

- **Backend**: FastAPI + Uvicorn (Python) on `127.0.0.1:8765`
- **Frontend**: Vanilla JS PWA with Vite, installable to home screen
- **Termux:Widget**: One-tap launcher from Android home screen
- **No root required** for core functionality
- **Local-only**: No external network connections; the API answers only its own page and local scripts, not other web pages

## Capability Status Labels

Every module reports one of:
- ✅ **Available** - Fully functional
- ⚠️ **Permission Required** - Needs Android permission grant
- 🔌 **Termux:API Required** - Needs Termux:API app installed
- 🔓 **Root Required** - Needs root access
- ❌ **Unsupported Hardware** - Hardware not present

## Quick Start

```bash
# Clone and install
cd /root/PhoneFlipper
./install.sh

# Start backend
./start.sh

# Open UI
termux-open-url http://127.0.0.1:8765
```

## Management Commands

| Command | Description |
|---------|-------------|
| `./start.sh` | Start backend |
| `./stop.sh` | Stop backend |
| `./restart.sh` | Restart backend |
| `./status.sh` | Check status |
| `./doctor.sh` | Full diagnostics |
| `phoneflipper <cmd>` | CLI wrapper (after install) |

## Termux:Widget Setup

The installer creates:
- `~/.shortcuts/PhoneFlipper.sh` - Main launcher (starts backend + opens UI)
- `~/.shortcuts/tasks/PhoneFlipper.sh` - Background task (starts backend only)

**To enable:**
1. Long-press home screen → Widgets → Termux:Widget
2. Place widget on home screen
3. Tap widget → Select "PhoneFlipper"
4. Tap the widget icon to launch PhoneFlipper

## PWA Installation

1. Open `http://127.0.0.1:8765` in Chrome/Firefox
2. Browser menu → "Install app" / "Add to Home screen"
3. Works offline once backend is running

## Project Structure

```
PhoneFlipper/
├── backend/
│   ├── main.py              # FastAPI application
│   ├── requirements.txt     # Python dependencies
│   ├── modules/             # Feature modules
│   │   ├── capabilities.py  # Runtime capability detection
│   │   ├── network.py       # Network scanning
│   │   ├── bluetooth.py     # Bluetooth/BLE
│   │   ├── nfc.py           # NFC tags
│   │   ├── infrared.py      # IR transmit
│   │   ├── usb.py           # USB/OTG
│   │   ├── adb.py           # ADB diagnostics
│   │   ├── sensors.py       # Android sensors
│   │   ├── qr.py            # QR codes
│   │   ├── clipboard.py     # Clipboard
│   │   └── storage.py       # Persistent storage
│   └── frontend/dist/       # Built PWA (served as static)
├── frontend/
│   ├── index.html           # PWA (single file, no build step needed for dev)
│   ├── vite.config.js       # Build config
│   ├── package.json         # Node deps
│   └── public/manifest.json # PWA manifest
├── install.sh               # Full installer
├── start.sh                 # Start backend
├── stop.sh                  # Stop backend
├── restart.sh               # Restart backend
├── status.sh                # Status check
├── doctor.sh                # Diagnostics
└── README.md                # This file
```

## Requirements

- **Termux** (from F-Droid/GitHub, not Play Store)
- **Termux:API** (from F-Droid/GitHub) - for hardware access
- **Termux:Widget** (from F-Droid/GitHub) - for home screen shortcuts
- Android 7.0+
- ~200MB storage

## Security Notes

- ✅ Local-only (binds to 127.0.0.1)
- ✅ No credential theft, brute force, or destructive actions
- ✅ No persistence, stealth, or evasion techniques
- ✅ Safe scan targets only (localhost/private IPs)
- ⚠️ For authorized testing only on your own devices/networks

## Troubleshooting

### Widget not appearing
```bash
# Verify shortcuts exist and are executable
ls -la ~/.shortcuts/PhoneFlipper.sh
ls -la ~/.shortcuts/tasks/PhoneFlipper.sh

# Refresh Termux:Widget (open Termux:Widget app and pull to refresh)
# Or reinstall Termux:Widget from F-Droid
```

### Backend won't start
```bash
# Check logs
./logs.sh  # or: tail -f logs/phoneflipper.log

# Run diagnostics
./doctor.sh
```

### Termux:API commands missing
```bash
# Install Termux:API from F-Droid (not Play Store)
# Then run: termux-setup-package-manager
```

### Port already in use
```bash
./stop.sh
# Or: kill $(lsof -t -i:8765)
./start.sh
```

## Development

```bash
# Frontend dev server (with API proxy)
cd frontend
npm run dev

# Backend with auto-reload
cd backend
../.venv/bin/python -m uvicorn main:app --reload --host 127.0.0.1 --port 8765
```

## License

MIT - For personal/educational use on authorized devices only.