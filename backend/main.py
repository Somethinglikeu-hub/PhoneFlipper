#!/usr/bin/env python3
"""
PhoneFlipper Backend - Main Application
A Termux-first mobile security/diagnostics toolkit inspired by Flipper Zero.
"""

import os
import sys
import json
import asyncio
import subprocess
import shutil
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field, asdict
from datetime import datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import uvicorn

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.modules.capabilities import CapabilityDetector
from backend.modules.network import NetworkScanner
from backend.modules.bluetooth import BluetoothScanner
from backend.modules.nfc import NFCScanner
from backend.modules.infrared import IRScanner
from backend.modules.usb import USBScanner
from backend.modules.adb import ADBScanner
from backend.modules.sensors import SensorScanner
from backend.modules.qr import QRScanner
from backend.modules.clipboard import ClipboardManager
from backend.modules.storage import StorageManager

# Configuration
@dataclass
class Config:
    host: str = "127.0.0.1"
    port: int = 8765
    debug: bool = False
    data_dir: Path = PROJECT_ROOT / "data"
    logs_dir: Path = PROJECT_ROOT / "logs"
    static_dir: Path = PROJECT_ROOT / "backend" / "frontend" / "dist"
    pid_file: Path = PROJECT_ROOT / "phoneflipper.pid"
    log_file: Path = PROJECT_ROOT / "logs" / "phoneflipper.log"

config = Config()

# Ensure directories exist
config.data_dir.mkdir(parents=True, exist_ok=True)
config.logs_dir.mkdir(parents=True, exist_ok=True)

# Global instances
capability_detector = CapabilityDetector()
network_scanner = NetworkScanner()
bluetooth_scanner = BluetoothScanner()
nfc_scanner = NFCScanner()
ir_scanner = IRScanner()
usb_scanner = USBScanner()
adb_scanner = ADBScanner()
sensor_scanner = SensorScanner()
qr_scanner = QRScanner()
clipboard_manager = ClipboardManager()
storage = StorageManager(config.data_dir)

# Capability cache
_capability_cache: Optional[Dict[str, Any]] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    global _capability_cache
    print(f"[PhoneFlipper] Starting on {config.host}:{config.port}")
    print(f"[PhoneFlipper] Data directory: {config.data_dir}")
    _capability_cache = await capability_detector.detect_all()
    print(f"[PhoneFlipper] Capabilities detected: {json.dumps(_capability_cache, indent=2)}")
    yield
    print("[PhoneFlipper] Shutting down...")


app = FastAPI(
    title="PhoneFlipper API",
    description="Mobile security/diagnostics toolkit for Termux",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================== MODELS ====================

class CapabilityResponse(BaseModel):
    module: str
    status: str  # available, permission_required, termux_api_required, root_required, unsupported_hardware
    details: Dict[str, Any] = Field(default_factory=dict)
    message: str = ""


class ScanRequest(BaseModel):
    target: Optional[str] = None
    options: Dict[str, Any] = Field(default_factory=dict)


class ScanResponse(BaseModel):
    success: bool
    data: Any = None
    error: Optional[str] = None
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())


class HealthResponse(BaseModel):
    status: str
    backend: str
    version: str
    uptime_seconds: float
    capabilities_cached: bool


# ==================== CORE ENDPOINTS ====================

@app.get("/health", response_model=HealthResponse)
async def health():
    """Health check endpoint."""
    import time
    start_time = getattr(app.state, 'start_time', time.time())
    return HealthResponse(
        status="ok",
        backend="PhoneFlipper",
        version="1.0.0",
        uptime_seconds=time.time() - start_time,
        capabilities_cached=_capability_cache is not None,
    )


@app.get("/api/capabilities", response_model=List[CapabilityResponse])
async def get_capabilities():
    """Get all capability detection results."""
    global _capability_cache
    if _capability_cache is None:
        _capability_cache = await capability_detector.detect_all()
    return [
        CapabilityResponse(module=k, status=v["status"], details=v["details"], message=v["message"])
        for k, v in _capability_cache.items()
    ]


@app.get("/api/capabilities/{module}")
async def get_capability(module: str):
    """Get capability for a specific module."""
    global _capability_cache
    if _capability_cache is None:
        _capability_cache = await capability_detector.detect_all()
    if module not in _capability_cache:
        raise HTTPException(status_code=404, detail=f"Module '{module}' not found")
    return CapabilityResponse(module=module, **_capability_cache[module])


# ==================== NETWORK MODULE ====================

@app.post("/api/network/scan", response_model=ScanResponse)
async def network_scan(request: ScanRequest):
    """Scan local network for devices."""
    try:
        result = await network_scanner.scan_network(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/network/port-scan", response_model=ScanResponse)
async def port_scan(request: ScanRequest):
    """Safe TCP port scan on target."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Target required")
        result = await network_scanner.port_scan(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/network/dns-lookup", response_model=ScanResponse)
async def dns_lookup(request: ScanRequest):
    """DNS lookup for domain."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Domain required")
        result = await network_scanner.dns_lookup(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/network/tls-info", response_model=ScanResponse)
async def tls_info(request: ScanRequest):
    """TLS certificate information."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Target required")
        result = await network_scanner.tls_info(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/network/http-headers", response_model=ScanResponse)
async def http_headers(request: ScanRequest):
    """HTTP security headers inspection."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="URL required")
        result = await network_scanner.http_headers(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# ==================== BLUETOOTH MODULE ====================

@app.post("/api/bluetooth/scan", response_model=ScanResponse)
async def bluetooth_scan(request: ScanRequest):
    """Scan for Bluetooth/BLE devices."""
    try:
        result = await bluetooth_scanner.scan(request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/bluetooth/device-info", response_model=ScanResponse)
async def bluetooth_device_info(request: ScanRequest):
    """Get detailed info for a Bluetooth device."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Device address required")
        result = await bluetooth_scanner.device_info(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# ==================== NFC MODULE ====================

@app.post("/api/nfc/scan", response_model=ScanResponse)
async def nfc_scan(request: ScanRequest):
    """Scan for NFC tags."""
    try:
        result = await nfc_scanner.scan(request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/nfc/tag-info", response_model=ScanResponse)
async def nfc_tag_info(request: ScanRequest):
    """Get NFC tag information."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Tag ID required")
        result = await nfc_scanner.tag_info(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# ==================== INFRARED MODULE ====================

@app.post("/api/ir/transmit", response_model=ScanResponse)
async def ir_transmit(request: ScanRequest):
    """Transmit IR signal."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="IR code required")
        result = await ir_scanner.transmit(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.get("/api/ir/frequencies", response_model=ScanResponse)
async def ir_frequencies():
    """Get supported IR frequencies."""
    try:
        result = await ir_scanner.get_frequencies()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# ==================== USB MODULE ====================

@app.post("/api/usb/scan", response_model=ScanResponse)
async def usb_scan(request: ScanRequest):
    """Scan USB/OTG devices."""
    try:
        result = await usb_scanner.scan(request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/usb/device-info", response_model=ScanResponse)
async def usb_device_info(request: ScanRequest):
    """Get USB device details."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Device path required")
        result = await usb_scanner.device_info(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# ==================== ADB MODULE ====================

@app.post("/api/adb/devices", response_model=ScanResponse)
async def adb_devices(request: ScanRequest):
    """List ADB devices."""
    try:
        result = await adb_scanner.list_devices(request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/adb/shell", response_model=ScanResponse)
async def adb_shell(request: ScanRequest):
    """Execute ADB shell command."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Command required")
        result = await adb_scanner.shell(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/adb/info", response_model=ScanResponse)
async def adb_info(request: ScanRequest):
    """Get device info via ADB."""
    try:
        result = await adb_scanner.get_info(request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# ==================== SENSORS MODULE ====================

@app.post("/api/sensors/list", response_model=ScanResponse)
async def sensors_list(request: ScanRequest):
    """List available sensors."""
    try:
        result = await sensor_scanner.list_sensors(request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/sensors/read", response_model=ScanResponse)
async def sensors_read(request: ScanRequest):
    """Read sensor data."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Sensor name required")
        result = await sensor_scanner.read_sensor(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# ==================== QR/BARCODE MODULE ====================

@app.post("/api/qr/generate", response_model=ScanResponse)
async def qr_generate(request: ScanRequest):
    """Generate QR code."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Text content required")
        result = await qr_scanner.generate(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/qr/scan", response_model=ScanResponse)
async def qr_scan(request: ScanRequest):
    """Scan QR code from image data."""
    try:
        result = await qr_scanner.scan(request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# ==================== CLIPBOARD MODULE ====================

@app.post("/api/clipboard/get", response_model=ScanResponse)
async def clipboard_get(request: ScanRequest):
    """Get clipboard content."""
    try:
        result = await clipboard_manager.get()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/clipboard/set", response_model=ScanResponse)
async def clipboard_set(request: ScanRequest):
    """Set clipboard content."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Text content required")
        result = await clipboard_manager.set(request.target)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# ==================== STORAGE MODULE ====================

@app.get("/api/storage/devices", response_model=ScanResponse)
async def storage_devices():
    """List saved devices."""
    try:
        result = storage.list_devices()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/storage/devices", response_model=ScanResponse)
async def storage_save_device(request: ScanRequest):
    """Save a device."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Device data required")
        result = storage.save_device(json.loads(request.target) if isinstance(request.target, str) else request.target)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.delete("/api/storage/devices/{device_id}", response_model=ScanResponse)
async def storage_delete_device(device_id: str):
    """Delete a saved device."""
    try:
        result = storage.delete_device(device_id)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.get("/api/storage/history", response_model=ScanResponse)
async def storage_history(limit: int = 100):
    """Get scan history."""
    try:
        result = storage.get_history(limit)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/storage/export", response_model=ScanResponse)
async def storage_export(request: ScanRequest):
    """Export data as JSON/HTML report."""
    try:
        format_type = request.options.get("format", "json")
        result = storage.export(format_type)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# ==================== STATIC FILES & PWA ====================

# Serve static files if frontend exists
if config.static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(config.static_dir)), name="static")


@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the main PWA page."""
    index_file = config.static_dir / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return HTMLResponse("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>PhoneFlipper</title>
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <style>
            body { font-family: system-ui; max-width: 600px; margin: 2rem auto; padding: 1rem; text-align: center; }
            .status { padding: 1rem; border-radius: 8px; margin: 1rem 0; }
            .offline { background: #fee; border: 1px solid #fcc; color: #c00; }
            .online { background: #efe; border: 1px solid #cfc; color: #080; }
            button { padding: 0.75rem 1.5rem; font-size: 1rem; border: none; border-radius: 4px; cursor: pointer; }
            .btn-primary { background: #2563eb; color: white; }
        </style>
    </head>
    <body>
        <h1>📱 PhoneFlipper</h1>
        <div id="status" class="status offline">Backend offline - checking...</div>
        <button class="btn-primary" onclick="checkBackend()">Check Backend</button>
        <button class="btn-primary" onclick="openLauncher()">Open via Termux:Widget</button>
        <p><small>Frontend not built yet. Run <code>./install.sh</code> to build.</small></p>
        <script>
            async function checkBackend() {
                try {
                    const res = await fetch('/health');
                    const data = await res.json();
                    document.getElementById('status').className = 'status online';
                    document.getElementById('status').textContent = 'Backend online: ' + JSON.stringify(data);
                } catch (e) {
                    document.getElementById('status').className = 'status offline';
                    document.getElementById('status').textContent = 'Backend offline: ' + e.message;
                }
            }
            function openLauncher() {
                window.location.href = 'termux-widget://run/PhoneFlipper';
            }
            checkBackend();
            setInterval(checkBackend, 10000);
        </script>
    </body>
    </html>
    """)


@app.get("/manifest.json")
async def manifest():
    """PWA manifest."""
    return {
        "name": "PhoneFlipper",
        "short_name": "PhoneFlipper",
        "description": "Mobile security/diagnostics toolkit for Termux - Flipper Zero inspired",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#1e1e2e",
        "theme_color": "#2563eb",
        "orientation": "portrait-primary",
        "icons": [
            {
                "src": "/icon.svg",
                "sizes": "any",
                "type": "image/svg+xml",
                "purpose": "any maskable"
            }
        ],
        "categories": ["utilities", "security", "developer"],
        "shortcuts": [
            {
                "name": "Network Scan",
                "short_name": "Network",
                "description": "Scan local network for devices",
                "url": "/?tab=network",
                "icons": [{ "src": "/icon.svg", "sizes": "192x192" }]
            },
            {
                "name": "Bluetooth Scan",
                "short_name": "Bluetooth",
                "description": "Scan for Bluetooth/BLE devices",
                "url": "/?tab=bluetooth",
                "icons": [{ "src": "/icon.svg", "sizes": "192x192" }]
            }
        ]
    }


@app.get("/sw.js")
async def service_worker():
    """Service worker for PWA."""
    sw_content = """
const CACHE_NAME = 'phoneflipper-v1';
const urlsToCache = ['/', '/manifest.json'];

self.addEventListener('install', event => {
    event.waitUntil(
        caches.open(CACHE_NAME).then(cache => cache.addAll(urlsToCache))
    );
    self.skipWaiting();
});

self.addEventListener('activate', event => {
    event.waitUntil(self.clients.claim());
});

self.addEventListener('fetch', event => {
    event.respondWith(
        caches.match(event.request).then(response => {
            return response || fetch(event.request).catch(() => caches.match('/'));
        })
    );
});
"""
    return Response(content=sw_content, media_type="application/javascript")


# ==================== MAIN ====================

def main():
    import time
    app.state.start_time = time.time()
    
    # Write PID file
    config.pid_file.write_text(str(os.getpid()))
    
    uvicorn.run(
        app,
        host=config.host,
        port=config.port,
        log_level="info" if not config.debug else "debug",
        access_log=config.debug,
    )


if __name__ == "__main__":
    main()