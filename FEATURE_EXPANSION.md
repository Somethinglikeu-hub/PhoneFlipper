# PhoneFlipper Feature Expansion Roadmap

## Vision
Transform PhoneFlipper into a comprehensive "Pocket Flipper" for Android — a modular, plugin-based security/diagnostics toolkit that maximizes every capability of the Poco F7 Pro (Snapdragon 8 Gen 3) plus optional external modules (ESP32-S3, CC1101, RFID, nRF24) via USB-OTG/Bluetooth.

## Current Architecture Summary
- **Backend**: FastAPI + Uvicorn on 127.0.0.1:8765
- **Frontend**: Single-file vanilla JS PWA (index.html, ~45KB), Vite build
- **Modules**: 13 capability modules (network, bluetooth, nfc, infrared, usb, adb, sensors, qr, clipboard, storage, capabilities, root, termux_widget)
- **Runtime**: Termux + Termux:API (primary), root optional, no external deps
- **Storage**: JSON files in `/data` (devices, history, config)
- **PWA**: Service worker v2, installable, offline-capable

## Capability Matrix: Poco F7 Pro (Snapdragon 8 Gen 3) + External Modules

| Capability | Phone Native | Termux:API | Root | ESP32-S3 (USB/BLE) | CC1101 (via ESP32) | RFID 125kHz (via ESP32) | nRF24 (via ESP32) |
|------------|-------------|------------|------|-------------------|-------------------|------------------------|------------------|
| Wi-Fi scan (SSID/BSSID/chan/RSSI) | ✅ | ✅ | - | - | - | - | - |
| Wi-Fi Direct / P2P | ✅ | ⚠️ | - | - | - | - | - |
| LAN device discovery (ARP/NDP) | ✅ | ✅ | - | - | - | - | - |
| Port scan (safe, localhost/private) | ✅ | - | - | - | - | - | - |
| DNS/TLS/HTTP header inspection | ✅ | - | - | - | - | - | - |
| Bluetooth Classic scan | ✅ | ❌ | - | ✅ | - | - | - |
| BLE scan (RSSI, services, chars) | ✅ | ❌ | - | ✅ | - | - | - |
| BLE GATT read/write/notify | ✅ | ❌ | - | ✅ | - | - | - |
| BLE peripheral/advertiser mode | ✅ | ❌ | - | ✅ | - | - | - |
| NFC reader/writer (NDEF) | ✅ | ✅ | - | ✅ | - | - | - |
| ISO-DEP / APDU console | ✅ | ⚠️ | - | ✅ | - | - | - |
| HCE card emulation | ✅ | ❌ | - | ✅ | - | - | - |
| IR transmit (blaster) | ❌* | ✅ | - | ✅ | - | - | - |
| IR receive (learn) | ❌ | ❌ | - | ✅ | - | - | - |
| USB/OTG device enumeration | ✅ | ✅ | - | - | - | - | - |
| USB serial (CDC/ACM) | ✅ | ⚠️ | - | ✅ | - | - | - |
| CC1101 Sub-GHz (300-928 MHz) | ❌ | - | - | ✅ | ✅ | - | - |
| RFID 125 kHz (EM4100/T5577) | ❌ | - | - | ✅ | - | ✅ | - |
| nRF24 (2.4 GHz Nordic) | ❌ | - | - | ✅ | - | - | ✅ |
| GPIO/UART/I2C/SPI console | ❌ | - | - | ✅ | - | - | - |
| Root-only features (raw sockets, etc.) | - | - | ✅ | - | - | - | - |

*Poco F7 Pro lacks IR blaster hardware. External ESP32-S3 with IR LED required.

## Implementation Phases (11 Phases)

### Phase 0: Stabilize & Fix (Week 1) — **START HERE**
- [ ] Fix start.sh/stop.sh race condition (orphaned uvicorn processes on port 8765)
- [ ] Add robust PID tracking with process group kill
- [ ] Fix network.py scan timeout parameters (currently ignores scan_timeout in some paths)
- [ ] Fix plugin_base.py import errors if any
- [ ] Migrate network.py to use asyncio timeout properly throughout
- [ ] Add health check endpoint that verifies all modules load
- [ ] Add structured logging (JSON lines) to phoneflipper.log
- [ ] Create Capability Matrix screen in frontend (reads /api/capabilities, shows table)
- [ ] Add test/demo mode with synthetic signals for offline development
- [ ] Unit tests for all existing modules (pytest)

### Phase 1: NFC Deep Dive (Week 1-2)
**New Module**: `backend/modules/nfc_advanced.py`
- NDEF record parser (Text, URI, Smart Poster, Handover, BT/WiFi config)
- ISO-DEP / APDU console (raw command/response, T=CL emulation)
- Tag history with auto-save to storage
- Saved tags manager (folders, tags, notes, export)
- Protocol detection (ISO 14443-A/B, ISO 15693, FeliCa, Mifare Classic/Ultralight/DESFire)
- Hex viewer with byte highlighting, ASCII, endian toggle
- HCE card emulation for test cards (NDEF, ISO-DEP, FeliCa)
- Termux:API integration + optional PN532 via ESP32 for unsupported tags

### Phase 2: IR Universal Remote (Week 2)
**New Module**: `backend/modules/ir_advanced.py`
- IR frequency detection (38/40/56 kHz via termux-infrared-frequencies)
- IR code database (built-in: Samsung, LG, Sony, Panasonic, TCL, Hisense, AC brands)
- Custom remote creator (learn from existing remote via ESP32 IR receiver)
- Macros/sequences (power → input → volume with delays)
- Favorites with home screen widgets
- IR receiver support via ESP32-S3 (GPIO + TSOP38238)
- Raw timing capture → protocol decode (NEC, RC5, RC6, Sony, Samsung, LG, JVC, Panasonic)

### Phase 3: Advanced BLE (Week 2-3)
**New Module**: `backend/modules/ble_advanced.py`
- BLE scanner with live RSSI graph (Chart.js / canvas)
- Manufacturer data decoder (Apple, Google, Samsung, Xiaomi, Tile, AirTag, Eddystone, iBeacon)
- UUID/Service/Characteristic explorer (read/write/notify/indicate)
- GATT peripheral mode (advertise custom services, respond to reads/writes)
- BLE advertiser (custom payload, interval, TX power)
- Device history with persistent MAC randomization tracking
- Pairing/bonding helper (Just Works, Passkey, OOB)
- BLE 5.0 features (2M PHY, Coded PHY, Extended Advertising) detection

### Phase 4: Wi-Fi & Network Diagnostics (Week 3)
**Extend**: `backend/modules/network.py` → `network_advanced.py`
- Wi-Fi scanner: SSID, BSSID, channel, freq, RSSI, security (WPA2/3, OWE, SAE), vendor OUI
- Channel visualization (2.4/5/6 GHz heatmap, overlap detection)
- LAN device discovery (ARP, NDP, mDNS, SSDP, UPnP)
- Ping/latency tests with jitter histogram
- DNS tools (dig-like, DNSSEC validation, DoH/DoT test)
- Port/service inventory for user-owned devices only (safe defaults)
- Wi-Fi Direct (P2P) device discovery & connection
- Network diagnostics (gateway, DNS, MTU, bufferbloat, speed test via fast.com API)
- VLAN/CDP/LLDP neighbor discovery

### Phase 5: USB/OTG & ESP32 Companion (Week 3-4)
**New Modules**: `backend/modules/usb_advanced.py`, `backend/modules/esp32_companion.py`
- USB device explorer: VID/PID, interfaces, endpoints, descriptors (device/config/interface/endpoint/string)
- Serial devices (CDC/ACM, FTDI, CH340, CP210x, PL2303) with terminal console
- USB-OTG module auto-detection (ESP32-S3, CC1101, RFID, nRF24 boards)
- ESP32-S3 companion protocol over USB serial (CDC) + BLE fallback
- Auto module detection + firmware/version reporting
- Extensible command API (JSON-RPC over serial):
  - `ping`, `get_info`, `gpio_read`, `gpio_write`, `i2c_scan`, `i2c_read`, `i2c_write`, `spi_transfer`, `uart_send`, `uart_recv`
  - `cc1101_*`, `rfid_*`, `nrf24_*` sub-commands
- OTA firmware update via USB DFU / BLE DFU

### Phase 6: CC1101 Sub-GHz (Week 4-5)
**New Module**: `backend/modules/cc1101.py` (requires ESP32-S3 + CC1101 module)
- Spectrum analyzer (waterfall, FFT, 300-928 MHz, configurable RBW)
- RSSI vs frequency scan (peak detection, channel mapping)
- Frequency presets (ISM 315/433/868/915 MHz, common remotes, sensors, meters)
- Signal recording (IQ samples → .sigmf or custom format)
- Waveform visualization (time domain, pulse timing, Manchester/FSK/ASK/OOK decode)
- Modulation/protocol identification (auto-detect: OOK/FSK/ASK, Manchester, PWM, custom)
- Signal comparison (overlay, diff, correlation)
- Decoding: Weather stations, TPMS, garage doors, remotes, water/gas/electric meters
- Save signals with metadata (freq, modulation, baud, protocol guess, notes, tags)
- **Transmission/Replay**: ONLY for explicitly selected user-owned/test signals on legal frequencies
- Safety: frequency whitelist per region (EU/US/JP), duty cycle enforcement, TX power limits

### Phase 7: RFID 125 kHz & nRF24 (Week 5)
**New Modules**: `backend/modules/rfid_125khz.py`, `backend/modules/nrf24.py`
- **RFID 125 kHz** (via ESP32 + RDM6300/PN532 in 125kHz mode):
  - Read EM4100, EM4200, T5577, HID Prox, Indala
  - Analyze: dump raw bits, detect encoding, extract facility/code
  - Emulate: T5577 programmable tags (write user-owned lab tags only)
- **nRF24** (via ESP32 + nRF24L01+):
  - Spectrum/activity scan (2.4 GHz channels 0-125)
  - Sniff Enhanced ShockBurst packets (address, PID, payload)
  - Analyze: packet timing, retransmissions, ACK/NACK
  - Experiment with user-owned hardware (drones, mice, keyboards, custom)

### Phase 8: Signal Library & Protocol Analyzer (Week 5-6)
**New Module**: `backend/modules/signal_library.py`
- Unified storage for NFC, RFID, IR, BLE, Sub-GHz captures
- Folder/tag/notes system with full-text search
- Import/export: .sigmf, .sub, .ir, .nfc, JSON, CSV
- Backups (auto + manual, encrypted optional)
- **Protocol Analyzer**: auto-identify known protocols, explain fields human-readable
  - NFC: NDEF, Mifare, ISO-DEP APDU trace
  - IR: NEC, RC5, RC6, Sony, Samsung, LG, raw timing table
  - BLE: GATT service/char decode, standard UUIDs (Battery, HID, DFU, etc.)
  - Sub-GHz: OOK/FSK/Manchester, common device templates
  - RFID: EM4100, T5577 config blocks
- Hex/Binary viewer: byte highlighting, endian toggle, ASCII, XOR/checksum/CRC utils
- Diff comparison between two captures (side-by-side, unified diff)

### Phase 9: Live Graphs & Automation (Week 6)
**Frontend + Backend**:
- Live graphs (Chart.js / uPlot):
  - RSSI over time (BLE, Wi-Fi, Sub-GHz)
  - Frequency activity waterfall (CC1101)
  - BLE signal strength per device
  - Captured waveform/pulse timing (IR, Sub-GHz)
- Automation/Macros system (safe sequences):
  - "Scan → Identify → Save → Analyze" workflows
  - Visual builder (blocks: scan, filter, save, notify, export)
  - Scheduled runs (cron-like, Termux:Tasker integration)
  - Conditional logic (if RSSI > -70, if protocol == "NEC", etc.)
- Device Profiles: combine BLE/Wi-Fi/NFC/RF observations for same physical device
- Offline protocol/vendor database (bundled JSON, updateable)

### Phase 10: Local AI Assistant & Polish (Week 6-7)
**New Module**: `backend/modules/local_ai.py`
- Local LLM via llama.cpp (GGUF, 1-3B params) or ONNX Runtime
- Capabilities: explain capture, suggest protocol type, summarize unknown packets, recommend debugging steps
- Runs fully offline — no captures leave device
- Model: SmolLM2-1.7B, Phi-3-mini, or Nemotron-3-8B quantized (Q4_K_M ~5GB)
- Integration: long-press any capture → "Ask AI"
- Privacy: strict sandbox, no network access, optional API mode for user-owned cloud

**UI/UX Polish**:
- Full dark theme (Catppuccin Mocha), large touch targets (48dp min)
- Responsive landscape mode (split pane: list + detail)
- Dashboard cards (configurable, drag-drop)
- Terminal-style expert views (raw logs, hex dump, REPL)
- Accessibility (TalkBack, high contrast, font scaling)
- PWA v3: background sync, periodic background fetch for scheduled scans

### Phase 11: Safety, Tests, Hardening (Week 7-8)
- Root features: optional, isolated behind capability detection, full no-root operation
- Every hardware feature: graceful "hardware unavailable" UI (no crashes)
- Capability Matrix screen: auto-detect + manual override, export as JSON/HTML
- Robust logging: structured JSONL, rotation, log levels, remote syslog optional
- Permission handling: runtime requests, explain rationale, fallback paths
- Crash recovery: auto-restart, state persistence, corrupted DB recovery
- Test/Demo mode: synthetic signals for all modules (no hardware needed)
- Unit tests: >80% coverage for backend modules
- Integration tests: full API flows, PWA offline scenarios
- CI/CD: GitHub Actions (lint, test, build, apk via termux-create-package)

## Dependency Order
```
Phase 0 (stabilize) → Phase 1 (NFC) → Phase 2 (IR) → Phase 3 (BLE)
                                    ↓
Phase 4 (Wi-Fi) ← Phase 5 (USB/ESP32) → Phase 6 (CC1101) → Phase 7 (RFID/nRF24)
                                    ↓
Phase 8 (Signal Lib) ← Phase 9 (Graphs/Auto) → Phase 10 (Local AI/UI) → Phase 11 (Hardening)
```

## New Module Structure
```
backend/modules/
├── __init__.py              # exports all
├── capabilities.py          # existing
├── network.py               # existing → network_advanced.py
├── bluetooth.py             # existing → ble_advanced.py
├── nfc.py                   # existing → nfc_advanced.py
├── infrared.py              # existing → ir_advanced.py
├── usb.py                   # existing → usb_advanced.py
├── adb.py                   # existing
├── sensors.py               # existing
├── qr.py                    # existing
├── clipboard.py             # existing
├── storage.py               # existing
├── plugin_base.py           # NEW: base class for all modules
├── nfc_advanced.py          # Phase 1
├── ir_advanced.py           # Phase 2
├── ble_advanced.py          # Phase 3
├── network_advanced.py      # Phase 4
├── usb_advanced.py          # Phase 5
├── esp32_companion.py       # Phase 5
├── cc1101.py                # Phase 6
├── rfid_125khz.py           # Phase 7
├── nrf24.py                 # Phase 7
├── signal_library.py        # Phase 8
├── protocol_analyzer.py     # Phase 8
├── hex_viewer.py            # Phase 8
├── live_graphs.py           # Phase 9
├── automation.py            # Phase 9
├── device_profiles.py       # Phase 9
├── offline_db.py            # Phase 9
├── local_ai.py              # Phase 10
└── capability_matrix.py     # Phase 0/11
```

## Plugin Architecture (plugin_base.py)
```python
class PluginBase:
    name: str
    version: str
    description: str
    requires_hardware: List[str]  # ["nfc", "ir_blaster", "cc1101", "esp32"]
    requires_root: bool
    requires_termux_api: List[str]
    
    async def initialize(self, config: Dict) -> bool
    async def shutdown(self)
    async def health_check(self) -> Dict
    def get_api_routes(self) -> List[Route]  # FastAPI routes
    def get_frontend_components(self) -> Dict  # Vue/React components or HTML/JS snippets
    def get_capability_info(self) -> Capability
```

## Frontend Extension Strategy
- Keep single-file index.html for PWA simplicity
- New tabs loaded via dynamic import (ES modules) or iframe for heavy views
- Web Workers for: signal processing, hex diff, protocol analysis, graph rendering
- IndexedDB for: large captures, offline AI model, signal library
- Service Worker: cache v3 with background sync for scheduled scans

## External Hardware Interfaces

### ESP32-S3 Companion (USB Serial + BLE)
```
Commands (JSON-RPC 2.0 over CDC/ACM):
{
  "jsonrpc": "2.0", "id": 1, "method": "gpio_write",
  "params": {"pin": 4, "value": 1}
}

Responses:
{"jsonrpc": "2.0", "id": 1, "result": {"success": true}}
```

### CC1101 Module (via ESP32)
```
Sub-commands under "cc1101":
- set_freq(freq_hz), set_modulation(mod), set_baud(baud)
- scan(start_hz, end_hz, step_hz, dwell_ms) → RSSI[]
- record(freq_hz, duration_ms, sample_rate) → IQ samples[]
- transmit(freq_hz, modulation, data_bytes, repeats)
- decode(protocol_hint, iq_samples) → decoded packets[]
```

### RFID 125 kHz (via ESP32)
```
Sub-commands under "rfid":
- read() → {type, uid, raw_bits}
- analyze(raw_bits) → {encoding, facility, code, valid}
- emulate(tag_type, uid, facility, code)  # T5577 only
```

### nRF24 (via ESP32)
```
Sub-commands under "nrf24":
- scan(channels[]) → activity[]
- sniff(address, channel) → packets[]
- inject(address, channel, payload)
```

## Security & Safety Boundaries
- ✅ User's own devices, authorized networks, lab tags
- ✅ Read-only scanning, passive analysis
- ✅ Transmission ONLY for explicitly user-selected test signals
- ❌ Credential theft, payment card cloning, Wi-Fi deauth, brute force
- ❌ Persistence, stealth, evasion, malware deployment
- ❌ Unauthorized access to third-party devices/networks

## Testing Strategy
- Unit: pytest for each module (mock subprocess, test data parsing)
- Integration: start backend → hit all /api/* endpoints → verify schemas
- Hardware-in-loop: CI on device farm (optional), local test scripts
- PWA: Lighthouse CI, offline-first verification, installability
- Fuzzing: random payloads to protocol parsers

## Deliverables per Phase
1. Working backend module with tests
2. Frontend tab/component
3. Capability matrix entry
4. Storage schema updates
5. README section
6. Demo mode synthetic data

---

**Next Action**: Start Phase 0 — fix start.sh race condition, add robust process management, create capability matrix screen.