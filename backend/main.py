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
import base64
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field, asdict
from datetime import datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import uvicorn

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.local_only import rejection_reason
from backend.modules.capabilities import CapabilityDetector
from backend.modules.network import NetworkScanner
from backend.modules.network_advanced import NetworkAdvanced, WiFiNetwork
from backend.modules.bluetooth import BluetoothScanner
from backend.modules.ble_advanced import BLEAdvanced
from backend.modules.nfc import NFCScanner
from backend.modules.nfc_advanced import NFCAdvanced
from backend.modules.infrared import IRScanner
from backend.modules.ir_advanced import IRAdvanced, IRCode, IRMacro, IRFavorite
from backend.modules.usb import USBScanner
from backend.modules.usb_advanced import USBAdvanced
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
network_advanced = NetworkAdvanced()
bluetooth_scanner = BluetoothScanner()
ble_advanced = BLEAdvanced()
nfc_scanner = NFCScanner()
nfc_advanced = NFCAdvanced()
ir_scanner = IRScanner()
ir_advanced = IRAdvanced()
usb_scanner = USBScanner()
usb_advanced = USBAdvanced()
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


@app.middleware("http")
async def refuse_other_sites(request: Request, call_next):
    reason = rejection_reason(request.url.path, request.headers)
    if reason:
        return JSONResponse({"detail": f"Refused: {reason}"}, status_code=403)
    return await call_next(request)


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


# ==================== NETWORK ADVANCED MODULE ====================

@app.post("/api/network-advanced/wifi-scan", response_model=ScanResponse)
async def network_advanced_wifi_scan(request: ScanRequest):
    """Advanced Wi-Fi scan with detailed network info."""
    try:
        result = await network_advanced.wifi_scan(request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/network-advanced/channel-analysis", response_model=ScanResponse)
async def network_advanced_channel_analysis(request: ScanRequest):
    """Analyze Wi-Fi channel usage and overlap."""
    try:
        # Get networks from scan or cache
        networks_data = request.options.get("networks", [])
        networks = [WiFiNetwork(**n) for n in networks_data] if networks_data else None
        result = await network_advanced.channel_analysis(networks)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/network-advanced/lan-discovery", response_model=ScanResponse)
async def network_advanced_lan_discovery(request: ScanRequest):
    """Discover LAN devices with multiple methods."""
    try:
        target = request.target or request.options.get("target")
        result = await network_advanced.lan_discovery(target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/network-advanced/ping", response_model=ScanResponse)
async def network_advanced_ping(request: ScanRequest):
    """Comprehensive ping test with jitter histogram."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Target required")
        result = await network_advanced.ping_test(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/network-advanced/dns", response_model=ScanResponse)
async def network_advanced_dns(request: ScanRequest):
    """Comprehensive DNS lookup."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Domain required")
        result = await network_advanced.dns_lookup(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/network-advanced/tls", response_model=ScanResponse)
async def network_advanced_tls(request: ScanRequest):
    """Get TLS certificate info."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Target required")
        result = await network_advanced.tls_info(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/network-advanced/http-headers", response_model=ScanResponse)
async def network_advanced_http_headers(request: ScanRequest):
    """Inspect HTTP security headers."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="URL required")
        result = await network_advanced.http_headers(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/network-advanced/diagnostics", response_model=ScanResponse)
async def network_advanced_diagnostics(request: ScanRequest):
    """Comprehensive network diagnostics."""
    try:
        result = await network_advanced.diagnostics(request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.get("/api/network-advanced/interfaces", response_model=ScanResponse)
async def network_advanced_interfaces():
    """Get network interfaces."""
    try:
        interfaces = await network_advanced.get_interfaces()
        return ScanResponse(success=True, data={"interfaces": interfaces})
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/network-advanced/export", response_model=ScanResponse)
async def network_advanced_export(request: ScanRequest):
    """Export all network scan data."""
    try:
        format_type = request.options.get("format", "json")
        result = await network_advanced.export_scan(format_type)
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


# ==================== BLE ADVANCED MODULE ====================

@app.post("/api/ble-advanced/scan", response_model=ScanResponse)
async def ble_advanced_scan(request: ScanRequest):
    """Advanced BLE scan with full analysis."""
    try:
        result = await ble_advanced.scan(request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.get("/api/ble-advanced/devices", response_model=ScanResponse)
async def ble_advanced_list_devices():
    """List all cached BLE devices."""
    try:
        result = await ble_advanced.list_cached_devices()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.get("/api/ble-advanced/devices/{address}", response_model=ScanResponse)
async def ble_advanced_get_device(address: str):
    """Get a specific cached BLE device."""
    try:
        device = await ble_advanced.get_device(address)
        if device:
            return ScanResponse(success=True, data=asdict(device))
        return ScanResponse(success=False, error="Device not found")
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.get("/api/ble-advanced/devices/{address}/rssi-history", response_model=ScanResponse)
async def ble_advanced_rssi_history(address: str, limit: int = 50):
    """Get RSSI history for graphing."""
    try:
        history = await ble_advanced.get_device_history(address, limit)
        return ScanResponse(success=True, data={"address": address, "history": history})
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/ble-advanced/gatt/connect", response_model=ScanResponse)
async def ble_advanced_gatt_connect(request: ScanRequest):
    """Connect to BLE device and discover services."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Device address required")
        result = await ble_advanced.gatt_connect(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/ble-advanced/gatt/read", response_model=ScanResponse)
async def ble_advanced_gatt_read(request: ScanRequest):
    """Read GATT characteristic."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Device address required")
        handle = request.options.get("handle")
        if handle is None:
            return ScanResponse(success=False, error="Handle required")
        result = await ble_advanced.gatt_read(request.target, handle, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/ble-advanced/gatt/write", response_model=ScanResponse)
async def ble_advanced_gatt_write(request: ScanRequest):
    """Write GATT characteristic."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Device address required")
        handle = request.options.get("handle")
        value_hex = request.options.get("value_hex", "")
        if handle is None or not value_hex:
            return ScanResponse(success=False, error="Handle and value_hex required")
        value = bytes.fromhex(value_hex.replace(" ", ""))
        result = await ble_advanced.gatt_write(request.target, handle, value, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/ble-advanced/gatt/notify", response_model=ScanResponse)
async def ble_advanced_gatt_notify(request: ScanRequest):
    """Enable/disable GATT notifications."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Device address required")
        handle = request.options.get("handle")
        enable = request.options.get("enable", True)
        if handle is None:
            return ScanResponse(success=False, error="Handle required")
        result = await ble_advanced.gatt_notify(request.target, handle, enable, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/ble-advanced/pair", response_model=ScanResponse)
async def ble_advanced_pair(request: ScanRequest):
    """Pair with BLE device."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Device address required")
        result = await ble_advanced.pair(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/ble-advanced/unpair", response_model=ScanResponse)
async def ble_advanced_unpair(request: ScanRequest):
    """Unpair/remove BLE device."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Device address required")
        result = await ble_advanced.unpair(request.target)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/ble-advanced/clear-cache", response_model=ScanResponse)
async def ble_advanced_clear_cache():
    """Clear BLE device cache."""
    try:
        result = await ble_advanced.clear_cache()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.get("/api/ble-advanced/export", response_model=ScanResponse)
async def ble_advanced_export():
    """Export all BLE device data."""
    try:
        result = await ble_advanced.export_devices()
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


# ==================== NFC ADVANCED MODULE ====================

@app.post("/api/nfc-advanced/scan", response_model=ScanResponse)
async def nfc_advanced_scan(request: ScanRequest):
    """Advanced NFC scan with full analysis."""
    try:
        result = await nfc_advanced.scan(request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/nfc-advanced/tag-info", response_model=ScanResponse)
async def nfc_advanced_tag_info(request: ScanRequest):
    """Get detailed NFC tag info from history/saved."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Tag ID required")
        result = await nfc_advanced.tag_info(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/nfc-advanced/save-tag", response_model=ScanResponse)
async def nfc_advanced_save_tag(request: ScanRequest):
    """Save a tag to persistent storage."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Tag data required")
        tag_data = json.loads(request.target) if isinstance(request.target, str) else request.target
        result = await nfc_advanced.save_tag(tag_data)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.delete("/api/nfc-advanced/saved-tags/{tag_id}", response_model=ScanResponse)
async def nfc_advanced_delete_tag(tag_id: str):
    """Delete a saved tag."""
    try:
        result = await nfc_advanced.delete_saved_tag(tag_id)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.get("/api/nfc-advanced/saved-tags", response_model=ScanResponse)
async def nfc_advanced_list_saved():
    """List all saved tags."""
    try:
        result = await nfc_advanced.list_saved_tags()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.get("/api/nfc-advanced/history", response_model=ScanResponse)
async def nfc_advanced_history(limit: int = 50):
    """Get tag scan history."""
    try:
        result = await nfc_advanced.get_history(limit)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/nfc-advanced/clear-history", response_model=ScanResponse)
async def nfc_advanced_clear_history():
    """Clear tag history."""
    try:
        result = await nfc_advanced.clear_history()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/nfc-advanced/iso-dep", response_model=ScanResponse)
async def nfc_advanced_iso_dep(request: ScanRequest):
    """Send APDU command to ISO-DEP tag."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Tag ID required")
        apdu = request.options.get("apdu", "")
        result = await nfc_advanced.iso_dep_transceive(request.target, apdu, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/nfc-advanced/mifare-auth", response_model=ScanResponse)
async def nfc_advanced_mifare_auth(request: ScanRequest):
    """Authenticate Mifare Classic sector."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Tag ID required")
        block = request.options.get("block", 0)
        key_type = request.options.get("key_type", "A")
        key = request.options.get("key", "")
        result = await nfc_advanced.mifare_classic_auth(request.target, block, key_type, key)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/nfc-advanced/hex-dump", response_model=ScanResponse)
async def nfc_advanced_hex_dump(request: ScanRequest):
    """Generate hex dump of raw tag data."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Tag ID required")
        # Get tag from history/saved
        tag_info = await nfc_advanced.tag_info(request.target)
        if "error" in tag_info:
            return ScanResponse(success=False, error=tag_info["error"])
        
        raw_dump = tag_info.get("tag", {}).get("raw_dump", {})
        if not raw_dump:
            return ScanResponse(success=False, error="No raw data available")
        
        # Convert raw dump to bytes for hex dump
        dump_bytes = json.dumps(raw_dump).encode()
        hex_lines = nfc_advanced.hex_dump(dump_bytes)
        
        return ScanResponse(success=True, data={
            "tag_id": request.target,
            "hex_dump": hex_lines,
            "total_bytes": len(dump_bytes)
        })
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/nfc-advanced/hex-compare", response_model=ScanResponse)
async def nfc_advanced_hex_compare(request: ScanRequest):
    """Compare two tag dumps."""
    try:
        tag1_id = request.options.get("tag1")
        tag2_id = request.options.get("tag2")
        
        if not tag1_id or not tag2_id:
            return ScanResponse(success=False, error="Both tag1 and tag2 required")
        
        tag1_info = await nfc_advanced.tag_info(tag1_id)
        tag2_info = await nfc_advanced.tag_info(tag2_id)
        
        if "error" in tag1_info or "error" in tag2_info:
            return ScanResponse(success=False, error="One or both tags not found")
        
        raw1 = json.dumps(tag1_info.get("tag", {}).get("raw_dump", {})).encode()
        raw2 = json.dumps(tag2_info.get("tag", {}).get("raw_dump", {})).encode()
        
        diffs = nfc_advanced.compare_hex(raw1, raw2)
        
        return ScanResponse(success=True, data={
            "tag1": tag1_id,
            "tag2": tag2_id,
            "differences": diffs,
            "diff_count": len(diffs)
        })
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/nfc-advanced/calculate-crc", response_model=ScanResponse)
async def nfc_advanced_calculate_crc(request: ScanRequest):
    """Calculate CRC/checksum of data."""
    try:
        data_b64 = request.options.get("data_b64", "")
        algorithm = request.options.get("algorithm", "crc16")
        
        if not data_b64:
            return ScanResponse(success=False, error="data_b64 required")
        
        data = base64.b64decode(data_b64)
        crc = nfc_advanced.calculate_crc(data, algorithm)
        
        return ScanResponse(success=True, data={
            "algorithm": algorithm,
            "crc": crc,
            "data_length": len(data)
        })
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


# ==================== IR ADVANCED MODULE ====================

@app.get("/api/ir-advanced/frequencies", response_model=ScanResponse)
async def ir_advanced_frequencies():
    """Get supported IR frequencies (advanced)."""
    try:
        result = await ir_advanced.get_frequencies()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/ir-advanced/transmit", response_model=ScanResponse)
async def ir_advanced_transmit(request: ScanRequest):
    """Transmit IR signal from code name, JSON, or raw pattern."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Code name or JSON required")
        result = await ir_advanced.transmit(request.target, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/ir-advanced/transmit-raw", response_model=ScanResponse)
async def ir_advanced_transmit_raw(request: ScanRequest):
    """Transmit raw IR pattern."""
    try:
        pattern = request.options.get("pattern", [])
        frequency = request.options.get("frequency", 38000)
        repeat = request.options.get("repeat", 1)
        if not pattern:
            return ScanResponse(success=False, error="Pattern required")
        result = await ir_advanced.transmit_raw(pattern, frequency, repeat)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/ir-advanced/codes", response_model=ScanResponse)
async def ir_advanced_add_code(request: ScanRequest):
    """Add a custom IR code."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Code data required")
        code_data = json.loads(request.target) if isinstance(request.target, str) else request.target
        code = IRCode(**code_data)
        result = await ir_advanced.add_code(code)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.delete("/api/ir-advanced/codes/{name}", response_model=ScanResponse)
async def ir_advanced_delete_code(name: str):
    """Delete a custom IR code."""
    try:
        result = await ir_advanced.delete_code(name)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.get("/api/ir-advanced/codes", response_model=ScanResponse)
async def ir_advanced_list_codes(category: Optional[str] = None):
    """List all available IR codes."""
    try:
        result = await ir_advanced.list_codes(category)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.get("/api/ir-advanced/codes/{name}", response_model=ScanResponse)
async def ir_advanced_get_code(name: str):
    """Get a specific IR code."""
    try:
        result = await ir_advanced.get_code(name)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/ir-advanced/decode", response_model=ScanResponse)
async def ir_advanced_decode(request: ScanRequest):
    """Analyze raw timing and guess protocol."""
    try:
        pattern = request.options.get("pattern", [])
        if not pattern:
            return ScanResponse(success=False, error="Pattern required")
        result = ir_advanced.decode_raw_timing(pattern)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/ir-advanced/encode", response_model=ScanResponse)
async def ir_advanced_encode(request: ScanRequest):
    """Encode IR protocol to raw pattern."""
    try:
        protocol = request.options.get("protocol", "nec")
        address = request.options.get("address", 0)
        command = request.options.get("command", 0)
        
        if protocol == "nec":
            pattern = ir_advanced.encode_nec(address, command)
        elif protocol == "rc5":
            pattern = ir_advanced.encode_rc5(address, command)
        elif protocol == "sony":
            bits = request.options.get("bits", 12)
            pattern = ir_advanced.encode_sony(address, command, bits)
        else:
            return ScanResponse(success=False, error=f"Unsupported protocol: {protocol}")
        
        return ScanResponse(success=True, data={
            "protocol": protocol,
            "pattern": pattern,
            "frequency": 38000
        })
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# Macros
@app.post("/api/ir-advanced/macros", response_model=ScanResponse)
async def ir_advanced_add_macro(request: ScanRequest):
    """Add an IR macro/sequence."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Macro data required")
        macro_data = json.loads(request.target) if isinstance(request.target, str) else request.target
        macro = IRMacro(**macro_data)
        result = await ir_advanced.add_macro(macro)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.delete("/api/ir-advanced/macros/{name}", response_model=ScanResponse)
async def ir_advanced_delete_macro(name: str):
    """Delete a macro."""
    try:
        result = await ir_advanced.delete_macro(name)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.get("/api/ir-advanced/macros", response_model=ScanResponse)
async def ir_advanced_list_macros():
    """List all macros."""
    try:
        result = await ir_advanced.list_macros()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/ir-advanced/macros/{name}/run", response_model=ScanResponse)
async def ir_advanced_run_macro(name: str):
    """Execute a macro sequence."""
    try:
        result = await ir_advanced.run_macro(name)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# Favorites
@app.post("/api/ir-advanced/favorites", response_model=ScanResponse)
async def ir_advanced_add_favorite(request: ScanRequest):
    """Add a favorite IR code."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Favorite data required")
        fav_data = json.loads(request.target) if isinstance(request.target, str) else request.target
        favorite = IRFavorite(**fav_data)
        result = await ir_advanced.add_favorite(favorite)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.delete("/api/ir-advanced/favorites/{code_name}", response_model=ScanResponse)
async def ir_advanced_delete_favorite(code_name: str):
    """Remove a favorite."""
    try:
        result = await ir_advanced.delete_favorite(code_name)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.get("/api/ir-advanced/favorites", response_model=ScanResponse)
async def ir_advanced_list_favorites():
    """List all favorites."""
    try:
        result = await ir_advanced.list_favorites()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# ESP32 IR
@app.post("/api/ir-advanced/esp32/learn", response_model=ScanResponse)
async def ir_advanced_esp32_learn(request: ScanRequest):
    """Learn IR code via ESP32 receiver."""
    try:
        result = await ir_advanced.esp32_learn(request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/ir-advanced/esp32/transmit", response_model=ScanResponse)
async def ir_advanced_esp32_transmit(request: ScanRequest):
    """Transmit IR via ESP32."""
    try:
        pattern = request.options.get("pattern", [])
        frequency = request.options.get("frequency", 38000)
        if not pattern:
            return ScanResponse(success=False, error="Pattern required")
        result = await ir_advanced.esp32_transmit(pattern, frequency, request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# Export/Import
@app.get("/api/ir-advanced/export", response_model=ScanResponse)
async def ir_advanced_export():
    """Export all IR data."""
    try:
        result = await ir_advanced.export_all()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/ir-advanced/import", response_model=ScanResponse)
async def ir_advanced_import(request: ScanRequest):
    """Import IR data."""
    try:
        if not request.target:
            return ScanResponse(success=False, error="Import data required")
        data = json.loads(request.target) if isinstance(request.target, str) else request.target
        result = await ir_advanced.import_data(data)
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


# ==================== USB ADVANCED MODULE ====================

@app.post("/api/usb-advanced/scan", response_model=ScanResponse)
async def usb_advanced_scan(request: ScanRequest):
    """Advanced USB/OTG scan with full descriptor tree."""
    try:
        result = await usb_advanced.scan(request.options)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.get("/api/usb-advanced/devices", response_model=ScanResponse)
async def usb_advanced_list_devices():
    """List all cached USB devices."""
    try:
        result = await usb_advanced.list_devices()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.get("/api/usb-advanced/devices/{bus}/{device}", response_model=ScanResponse)
async def usb_advanced_get_device(bus: str, device: str):
    """Get a specific USB device."""
    try:
        dev = await usb_advanced.get_device(bus, device)
        if dev:
            return ScanResponse(success=True, data=asdict(dev))
        return ScanResponse(success=False, error="Device not found")
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.get("/api/usb-advanced/serial-ports", response_model=ScanResponse)
async def usb_advanced_serial_ports():
    """List all serial ports."""
    try:
        result = await usb_advanced.get_serial_ports()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/usb-advanced/device-info", response_model=ScanResponse)
async def usb_advanced_device_info(request: ScanRequest):
    """Get detailed USB device info."""
    try:
        bus = request.options.get("bus")
        device = request.options.get("device")
        if not bus or not device:
            return ScanResponse(success=False, error="bus and device required")
        result = await usb_advanced.device_info(bus, device)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# ==================== ESP32 COMPANION MODULE ====================

@app.post("/api/esp32/ping", response_model=ScanResponse)
async def esp32_ping():
    """Ping ESP32 companion."""
    try:
        result = await usb_advanced.esp32_ping()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/esp32/info", response_model=ScanResponse)
async def esp32_get_info():
    """Get ESP32 firmware and module info."""
    try:
        result = await usb_advanced.esp32_get_info()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# GPIO
@app.post("/api/esp32/gpio/read", response_model=ScanResponse)
async def esp32_gpio_read(request: ScanRequest):
    """Read GPIO pin."""
    try:
        pin = request.options.get("pin")
        if pin is None:
            return ScanResponse(success=False, error="pin required")
        result = await usb_advanced.esp32_gpio_read(pin)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/esp32/gpio/write", response_model=ScanResponse)
async def esp32_gpio_write(request: ScanRequest):
    """Write GPIO pin."""
    try:
        pin = request.options.get("pin")
        value = request.options.get("value")
        if pin is None or value is None:
            return ScanResponse(success=False, error="pin and value required")
        result = await usb_advanced.esp32_gpio_write(pin, value)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/esp32/gpio/mode", response_model=ScanResponse)
async def esp32_gpio_mode(request: ScanRequest):
    """Set GPIO mode."""
    try:
        pin = request.options.get("pin")
        mode = request.options.get("mode")
        if pin is None or mode is None:
            return ScanResponse(success=False, error="pin and mode required")
        result = await usb_advanced.esp32_gpio_mode(pin, mode)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# I2C
@app.post("/api/esp32/i2c/scan", response_model=ScanResponse)
async def esp32_i2c_scan():
    """Scan I2C bus."""
    try:
        result = await usb_advanced.esp32_i2c_scan()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/esp32/i2c/read", response_model=ScanResponse)
async def esp32_i2c_read(request: ScanRequest):
    """Read I2C register."""
    try:
        address = request.options.get("address")
        register = request.options.get("register")
        length = request.options.get("length", 1)
        if address is None or register is None:
            return ScanResponse(success=False, error="address and register required")
        result = await usb_advanced.esp32_i2c_read(address, register, length)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/esp32/i2c/write", response_model=ScanResponse)
async def esp32_i2c_write(request: ScanRequest):
    """Write I2C register."""
    try:
        address = request.options.get("address")
        register = request.options.get("register")
        data = request.options.get("data", [])
        if address is None or register is None:
            return ScanResponse(success=False, error="address and register required")
        result = await usb_advanced.esp32_i2c_write(address, register, data)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# SPI
@app.post("/api/esp32/spi/transfer", response_model=ScanResponse)
async def esp32_spi_transfer(request: ScanRequest):
    """SPI transfer."""
    try:
        data = request.options.get("data", [])
        cs_pin = request.options.get("cs_pin", 5)
        if not data:
            return ScanResponse(success=False, error="data required")
        result = await usb_advanced.esp32_spi_transfer(data, cs_pin)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# UART
@app.post("/api/esp32/uart/send", response_model=ScanResponse)
async def esp32_uart_send(request: ScanRequest):
    """UART send."""
    try:
        data = request.options.get("data", [])
        uart_num = request.options.get("uart_num", 1)
        if not data:
            return ScanResponse(success=False, error="data required")
        result = await usb_advanced.esp32_uart_send(data, uart_num)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/esp32/uart/recv", response_model=ScanResponse)
async def esp32_uart_recv(request: ScanRequest):
    """UART receive."""
    try:
        length = request.options.get("length")
        uart_num = request.options.get("uart_num", 1)
        timeout_ms = request.options.get("timeout_ms", 1000)
        if length is None:
            return ScanResponse(success=False, error="length required")
        result = await usb_advanced.esp32_uart_recv(length, uart_num, timeout_ms)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# CC1101
@app.post("/api/esp32/cc1101/set-freq", response_model=ScanResponse)
async def esp32_cc1101_set_freq(request: ScanRequest):
    """Set CC1101 frequency."""
    try:
        freq_hz = request.options.get("freq_hz")
        if freq_hz is None:
            return ScanResponse(success=False, error="freq_hz required")
        result = await usb_advanced.esp32_cc1101_set_freq(freq_hz)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/esp32/cc1101/set-modulation", response_model=ScanResponse)
async def esp32_cc1101_set_modulation(request: ScanRequest):
    """Set CC1101 modulation."""
    try:
        modulation = request.options.get("modulation")
        if modulation is None:
            return ScanResponse(success=False, error="modulation required")
        result = await usb_advanced.esp32_cc1101_set_modulation(modulation)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/esp32/cc1101/scan", response_model=ScanResponse)
async def esp32_cc1101_scan(request: ScanRequest):
    """CC1101 spectrum scan."""
    try:
        start_hz = request.options.get("start_hz", 300000000)
        end_hz = request.options.get("end_hz", 928000000)
        step_hz = request.options.get("step_hz", 200000)
        dwell_ms = request.options.get("dwell_ms", 10)
        result = await usb_advanced.esp32_cc1101_scan(start_hz, end_hz, step_hz, dwell_ms)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/esp32/cc1101/record", response_model=ScanResponse)
async def esp32_cc1101_record(request: ScanRequest):
    """CC1101 record signal."""
    try:
        freq_hz = request.options.get("freq_hz")
        duration_ms = request.options.get("duration_ms", 1000)
        sample_rate = request.options.get("sample_rate", 100000)
        if freq_hz is None:
            return ScanResponse(success=False, error="freq_hz required")
        result = await usb_advanced.esp32_cc1101_record(freq_hz, duration_ms, sample_rate)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/esp32/cc1101/transmit", response_model=ScanResponse)
async def esp32_cc1101_transmit(request: ScanRequest):
    """CC1101 transmit."""
    try:
        freq_hz = request.options.get("freq_hz")
        modulation = request.options.get("modulation")
        data = request.options.get("data", [])
        repeats = request.options.get("repeats", 1)
        if freq_hz is None or modulation is None or not data:
            return ScanResponse(success=False, error="freq_hz, modulation, and data required")
        result = await usb_advanced.esp32_cc1101_transmit(freq_hz, modulation, data, repeats)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/esp32/cc1101/decode", response_model=ScanResponse)
async def esp32_cc1101_decode(request: ScanRequest):
    """CC1101 decode signal."""
    try:
        protocol_hint = request.options.get("protocol_hint", "")
        iq_samples = request.options.get("iq_samples", [])
        if not iq_samples:
            return ScanResponse(success=False, error="iq_samples required")
        result = await usb_advanced.esp32_cc1101_decode(protocol_hint, iq_samples)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# RFID 125kHz
@app.post("/api/esp32/rfid/read", response_model=ScanResponse)
async def esp32_rfid_read():
    """Read RFID 125kHz tag."""
    try:
        result = await usb_advanced.esp32_rfid_read()
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/esp32/rfid/analyze", response_model=ScanResponse)
async def esp32_rfid_analyze(request: ScanRequest):
    """Analyze RFID data."""
    try:
        raw_bits = request.options.get("raw_bits")
        if not raw_bits:
            return ScanResponse(success=False, error="raw_bits required")
        result = await usb_advanced.esp32_rfid_analyze(raw_bits)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/esp32/rfid/emulate", response_model=ScanResponse)
async def esp32_rfid_emulate(request: ScanRequest):
    """Emulate RFID tag (T5577)."""
    try:
        tag_type = request.options.get("tag_type")
        uid = request.options.get("uid")
        facility = request.options.get("facility", 0)
        code = request.options.get("code", 0)
        if not tag_type or not uid:
            return ScanResponse(success=False, error="tag_type and uid required")
        result = await usb_advanced.esp32_rfid_emulate(tag_type, uid, facility, code)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# nRF24
@app.post("/api/esp32/nrf24/scan", response_model=ScanResponse)
async def esp32_nrf24_scan(request: ScanRequest):
    """nRF24 spectrum scan."""
    try:
        channels = request.options.get("channels")
        result = await usb_advanced.esp32_nrf24_scan(channels)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/esp32/nrf24/sniff", response_model=ScanResponse)
async def esp32_nrf24_sniff(request: ScanRequest):
    """nRF24 sniff packets."""
    try:
        address = request.options.get("address")
        channel = request.options.get("channel")
        if not address or channel is None:
            return ScanResponse(success=False, error="address and channel required")
        result = await usb_advanced.esp32_nrf24_sniff(address, channel)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/esp32/nrf24/inject", response_model=ScanResponse)
async def esp32_nrf24_inject(request: ScanRequest):
    """nRF24 inject packet."""
    try:
        address = request.options.get("address")
        channel = request.options.get("channel")
        payload = request.options.get("payload", [])
        if not address or channel is None or not payload:
            return ScanResponse(success=False, error="address, channel, and payload required")
        result = await usb_advanced.esp32_nrf24_inject(address, channel, payload)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# IR via ESP32
@app.post("/api/esp32/ir/learn", response_model=ScanResponse)
async def esp32_ir_learn(request: ScanRequest):
    """Learn IR via ESP32."""
    try:
        timeout = request.options.get("timeout", 10)
        result = await usb_advanced.esp32_ir_learn(timeout)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


@app.post("/api/esp32/ir/transmit", response_model=ScanResponse)
async def esp32_ir_transmit(request: ScanRequest):
    """Transmit IR via ESP32."""
    try:
        pattern = request.options.get("pattern", [])
        frequency = request.options.get("frequency", 38000)
        if not pattern:
            return ScanResponse(success=False, error="pattern required")
        result = await usb_advanced.esp32_ir_transmit(pattern, frequency)
        return ScanResponse(success=True, data=result)
    except Exception as e:
        return ScanResponse(success=False, error=str(e))


# ==================== NFC MODULE ====================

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

# Serve static files from dist folder
if config.static_dir.exists():
    # Mount assets folder at /assets (for JS, CSS, icons)
    assets_dir = config.static_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")
    # Mount icon.svg at root level
    icon_file = config.static_dir / "icon.svg"
    if icon_file.exists():
        @app.get("/icon.svg")
        async def serve_icon():
            return FileResponse(icon_file, media_type="image/svg+xml")
    # Mount manifest.json at root level
    manifest_file = config.static_dir / "manifest.json"
    if manifest_file.exists():
        @app.get("/manifest.json")
        async def serve_manifest():
            return FileResponse(manifest_file, media_type="application/manifest+json")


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


@app.get("/sw.js")
async def service_worker():
    """Service worker for PWA."""
    sw_content = """
const CACHE_NAME = 'phoneflipper-v2';
const urlsToCache = ['/', '/manifest.json', '/icon.svg'];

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