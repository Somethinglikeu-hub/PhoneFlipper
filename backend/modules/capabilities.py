#!/usr/bin/env python3
"""
Capability detection module for PhoneFlipper.
Detects hardware/software capabilities at runtime.
"""

import asyncio
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, asdict


@dataclass
class Capability:
    module: str
    status: str  # available, permission_required, termux_api_required, root_required, unsupported_hardware
    details: Dict[str, Any]
    message: str


class CapabilityDetector:
    """Detects capabilities of the Termux/Android environment."""
    
    def __init__(self):
        self.results: Dict[str, Capability] = {}
    
    async def detect_all(self) -> Dict[str, Any]:
        """Run all capability checks."""
        checks = [
            ("termux_api", self._check_termux_api),
            ("network", self._check_network),
            ("bluetooth", self._check_bluetooth),
            ("nfc", self._check_nfc),
            ("infrared", self._check_infrared),
            ("usb", self._check_usb),
            ("adb", self._check_adb),
            ("sensors", self._check_sensors),
            ("qr", self._check_qr),
            ("clipboard", self._check_clipboard),
            ("storage", self._check_storage),
            ("root", self._check_root),
            ("termux_widget", self._check_termux_widget),
        ]
        
        for name, check_func in checks:
            try:
                self.results[name] = await check_func()
            except Exception as e:
                self.results[name] = Capability(
                    module=name,
                    status="unsupported_hardware",
                    details={"error": str(e)},
                    message=f"Detection failed: {e}"
                )
        
        return {k: asdict(v) for k, v in self.results.items()}
    
    async def _check_termux_api(self) -> Capability:
        """Check if Termux:API is available."""
        api_commands = [
            "termux-api-start", "termux-battery-status", "termux-clipboard-get",
            "termux-wifi-scaninfo", "termux-bluetooth-scan", "termux-nfc",
            "termux-sensor", "termux-usb", "termux-infrared-transmit",
            "termux-open-url", "termux-notification"
        ]
        
        available = []
        missing = []
        for cmd in api_commands:
            if shutil.which(cmd):
                available.append(cmd)
            else:
                missing.append(cmd)
        
        if len(available) == len(api_commands):
            return Capability(
                module="termux_api",
                status="available",
                details={"available_commands": available},
                message="Termux:API fully available"
            )
        elif available:
            return Capability(
                module="termux_api",
                status="permission_required",
                details={"available_commands": available, "missing_commands": missing},
                message=f"Termux:API partially available ({len(available)}/{len(api_commands)} commands)"
            )
        else:
            return Capability(
                module="termux_api",
                status="termux_api_required",
                details={},
                message="Termux:API not installed. Install from F-Droid or Play Store"
            )
    
    async def _check_network(self) -> Capability:
        """Check network capabilities."""
        tools = ["ip", "ss", "netstat", "ping", "nslookup", "dig", "curl", "wget"]
        available = [t for t in tools if shutil.which(t)]
        
        # Check if we can scan wifi
        wifi_scan = False
        if shutil.which("termux-wifi-scaninfo"):
            try:
                result = subprocess.run(["termux-wifi-scaninfo"], capture_output=True, text=True, timeout=5)
                wifi_scan = result.returncode == 0
            except:
                pass
        
        return Capability(
            module="network",
            status="available" if available else "unsupported_hardware",
            details={
                "tools": available,
                "wifi_scan_via_termux_api": wifi_scan,
                "interfaces": await self._get_interfaces()
            },
            message="Network tools available" if available else "No network tools found"
        )
    
    async def _get_interfaces(self) -> List[Dict]:
        """Get network interfaces."""
        interfaces = []
        try:
            result = subprocess.run(["ip", "-j", "addr"], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                import json
                data = json.loads(result.stdout)
                for iface in data:
                    interfaces.append({
                        "name": iface.get("ifname"),
                        "flags": iface.get("flags"),
                        "addresses": [addr.get("local") for addr in iface.get("addr_info", [])]
                    })
        except:
            pass
        return interfaces
    
    async def _check_bluetooth(self) -> Capability:
        """Check Bluetooth capabilities."""
        has_termux_bt = shutil.which("termux-bluetooth-scan") is not None
        has_bluetoothctl = shutil.which("bluetoothctl") is not None
        has_hcitool = shutil.which("hcitool") is not None
        
        if has_termux_bt:
            try:
                result = subprocess.run(["termux-bluetooth-scan", "-t", "5"], capture_output=True, text=True, timeout=10)
                bt_works = result.returncode == 0
            except:
                bt_works = False
        else:
            bt_works = False
        
        if bt_works:
            return Capability(
                module="bluetooth",
                status="available",
                details={"termux_api": True, "bluetoothctl": has_bluetoothctl, "hcitool": has_hcitool},
                message="Bluetooth scanning available via Termux:API"
            )
        elif has_bluetoothctl or has_hcitool:
            return Capability(
                module="bluetooth",
                status="permission_required",
                details={"termux_api": has_termux_bt, "bluetoothctl": has_bluetoothctl, "hcitool": has_hcitool},
                message="Bluetooth tools available but may need permissions"
            )
        else:
            return Capability(
                module="bluetooth",
                status="unsupported_hardware",
                details={},
                message="No Bluetooth tools available"
            )
    
    async def _check_nfc(self) -> Capability:
        """Check NFC capabilities."""
        has_termux_nfc = shutil.which("termux-nfc") is not None
        
        if has_termux_nfc:
            try:
                result = subprocess.run(["termux-nfc", "-h"], capture_output=True, text=True, timeout=5)
                nfc_works = result.returncode == 0
            except:
                nfc_works = False
        else:
            nfc_works = False
        
        # Check for NFC hardware
        nfc_hardware = False
        try:
            with open("/proc/cmdline", "r") as f:
                if "nfc" in f.read().lower():
                    nfc_hardware = True
        except:
            pass
        
        if nfc_works:
            return Capability(
                module="nfc",
                status="available",
                details={"termux_api": True, "hardware_detected": nfc_hardware},
                message="NFC available via Termux:API"
            )
        elif nfc_hardware:
            return Capability(
                module="nfc",
                status="permission_required",
                details={"termux_api": has_termux_nfc, "hardware_detected": True},
                message="NFC hardware detected but Termux:API may need permissions"
            )
        else:
            return Capability(
                module="nfc",
                status="unsupported_hardware",
                details={"termux_api": has_termux_nfc, "hardware_detected": nfc_hardware},
                message="No NFC hardware or Termux:API support"
            )
    
    async def _check_infrared(self) -> Capability:
        """Check IR blaster capabilities."""
        has_termux_ir = shutil.which("termux-infrared-transmit") is not None
        has_ir_frequencies = shutil.which("termux-infrared-frequencies") is not None
        
        # Check for IR hardware
        ir_hardware = False
        try:
            for path in ["/sys/class/leds", "/sys/devices"]:
                result = subprocess.run(["find", path, "-name", "*ir*", "-o", "-name", "*infrared*"], 
                                       capture_output=True, text=True, timeout=5)
                if result.stdout.strip():
                    ir_hardware = True
                    break
        except:
            pass
        
        if has_termux_ir and has_ir_frequencies:
            return Capability(
                module="infrared",
                status="available",
                details={"termux_api": True, "hardware_detected": ir_hardware},
                message="IR transmitter available via Termux:API"
            )
        elif ir_hardware:
            return Capability(
                module="infrared",
                status="permission_required",
                details={"termux_api": has_termux_ir, "hardware_detected": True},
                message="IR hardware detected but Termux:API support needed"
            )
        else:
            return Capability(
                module="infrared",
                status="unsupported_hardware",
                details={"termux_api": has_termux_ir, "hardware_detected": ir_hardware},
                message="No IR blaster hardware detected"
            )
    
    async def _check_usb(self) -> Capability:
        """Check USB/OTG capabilities."""
        has_termux_usb = shutil.which("termux-usb") is not None
        has_lsusb = shutil.which("lsusb") is not None
        
        # Check USB devices
        usb_devices = []
        try:
            if has_lsusb:
                result = subprocess.run(["lsusb"], capture_output=True, text=True, timeout=5)
                if result.returncode == 0:
                    usb_devices = result.stdout.strip().split("\n")
            # Also check /sys/bus/usb/devices
            result = subprocess.run(["ls", "/sys/bus/usb/devices"], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                usb_devices.extend(result.stdout.strip().split("\n"))
        except:
            pass
        
        if has_termux_usb or has_lsusb:
            return Capability(
                module="usb",
                status="available",
                details={
                    "termux_api": has_termux_usb,
                    "lsusb": has_lsusb,
                    "devices_count": len([d for d in usb_devices if d])
                },
                message="USB/OTG inspection available"
            )
        else:
            return Capability(
                module="usb",
                status="permission_required",
                details={"termux_api": has_termux_usb, "lsusb": has_lsusb},
                message="USB tools not available, may need Termux:API or packages"
            )
    
    async def _check_adb(self) -> Capability:
        """Check ADB capabilities."""
        has_adb = shutil.which("adb") is not None
        
        devices = []
        if has_adb:
            try:
                result = subprocess.run(["adb", "devices"], capture_output=True, text=True, timeout=5)
                if result.returncode == 0:
                    lines = result.stdout.strip().split("\n")[1:]
                    devices = [l.split("\t")[0] for l in lines if l.strip() and not l.startswith("*")]
            except:
                pass
        
        if has_adb:
            return Capability(
                module="adb",
                status="available",
                details={"adb": True, "connected_devices": devices},
                message="ADB available"
            )
        else:
            return Capability(
                module="adb",
                status="permission_required",
                details={"adb": False},
                message="ADB not installed. Install 'android-tools' package"
            )
    
    async def _check_sensors(self) -> Capability:
        """Check sensor capabilities."""
        has_termux_sensor = shutil.which("termux-sensor") is not None
        
        sensors = []
        if has_termux_sensor:
            try:
                result = subprocess.run(["termux-sensor", "-l"], capture_output=True, text=True, timeout=5)
                if result.returncode == 0:
                    sensors = [s.strip() for s in result.stdout.strip().split("\n") if s.strip()]
            except:
                pass
        
        if has_termux_sensor and sensors:
            return Capability(
                module="sensors",
                status="available",
                details={"termux_api": True, "sensors": sensors},
                message=f"Sensors available via Termux:API ({len(sensors)} sensors)"
            )
        elif has_termux_sensor:
            return Capability(
                module="sensors",
                status="permission_required",
                details={"termux_api": True, "sensors": []},
                message="Termux:API sensor command available but no sensors listed"
            )
        else:
            return Capability(
                module="sensors",
                status="termux_api_required",
                details={"termux_api": False},
                message="Termux:API required for sensor access"
            )
    
    async def _check_qr(self) -> Capability:
        """Check QR code capabilities."""
        # We use Python libraries for this
        try:
            import qrcode
            from PIL import Image
            qr_gen = True
        except ImportError:
            qr_gen = False
        
        # Check for camera/barcode scanning via Termux:API
        has_termux_camera = shutil.which("termux-camera-photo") is not None
        
        return Capability(
            module="qr",
            status="available" if qr_gen else "permission_required",
            details={
                "generation": qr_gen,
                "scanning_via_camera": has_termux_camera,
                "scanning_note": "QR scanning requires camera permission and Termux:API"
            },
            message="QR generation available" if qr_gen else "QR libraries not installed"
        )
    
    async def _check_clipboard(self) -> Capability:
        """Check clipboard capabilities."""
        has_termux_clipboard = shutil.which("termux-clipboard-get") is not None and \
                               shutil.which("termux-clipboard-set") is not None
        
        if has_termux_clipboard:
            return Capability(
                module="clipboard",
                status="available",
                details={"termux_api": True},
                message="Clipboard access via Termux:API"
            )
        else:
            return Capability(
                module="clipboard",
                status="termux_api_required",
                details={"termux_api": has_termux_clipboard},
                message="Termux:API required for clipboard access"
            )
    
    async def _check_storage(self) -> Capability:
        """Check storage capabilities."""
        data_dir = Path("/root/PhoneFlipper/data")
        writable = False
        try:
            data_dir.mkdir(parents=True, exist_ok=True)
            test_file = data_dir / ".write_test"
            test_file.write_text("test")
            test_file.unlink()
            writable = True
        except:
            pass
        
        # Check Termux storage access
        has_termux_storage = shutil.which("termux-storage-get") is not None
        
        return Capability(
            module="storage",
            status="available" if writable else "permission_required",
            details={
                "local_writable": writable,
                "termux_storage_api": has_termux_storage,
                "data_dir": str(data_dir)
            },
            message="Local storage writable" if writable else "Storage permission needed"
        )
    
    async def _check_root(self) -> Capability:
        """Check root access."""
        is_root = os.geteuid() == 0
        has_su = shutil.which("su") is not None
        has_magisk = shutil.which("magisk") is not None
        
        return Capability(
            module="root",
            status="available" if is_root else "root_required",
            details={
                "is_root": is_root,
                "su_available": has_su,
                "magisk": has_magisk,
                "uid": os.geteuid()
            },
            message="Running as root" if is_root else "Not running as root (some features limited)"
        )
    
    async def _check_termux_widget(self) -> Capability:
        """Check Termux:Widget integration."""
        shortcuts_dir = Path.home() / ".shortcuts"
        tasks_dir = shortcuts_dir / "tasks"
        
        shortcuts_exists = shortcuts_dir.exists()
        tasks_exists = tasks_dir.exists()
        shortcuts_writable = False
        
        try:
            test_file = shortcuts_dir / ".write_test"
            test_file.write_text("test")
            test_file.unlink()
            shortcuts_writable = True
        except:
            pass
        
        # Check if Termux:Widget app is installed (can't detect directly, but we can check the dirs)
        return Capability(
            module="termux_widget",
            status="available" if shortcuts_exists and shortcuts_writable else "permission_required",
            details={
                "shortcuts_dir": str(shortcuts_dir),
                "shortcuts_exists": shortcuts_exists,
                "tasks_dir": str(tasks_dir),
                "tasks_exists": tasks_exists,
                "writable": shortcuts_writable
            },
            message="Termux:Widget shortcut directories ready" if shortcuts_exists and shortcuts_writable 
                   else "Termux:Widget directories need setup"
        )


async def main():
    detector = CapabilityDetector()
    results = await detector.detect_all()
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    asyncio.run(main())