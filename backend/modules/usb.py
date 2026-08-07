#!/usr/bin/env python3
"""
USB/OTG device inspection module for PhoneFlipper.
"""

import asyncio
import json
import shutil
import subprocess
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class USBDevice:
    bus: str
    device: str
    vendor_id: str
    product_id: str
    vendor_name: Optional[str] = None
    product_name: Optional[str] = None
    device_class: Optional[str] = None
    device_subclass: Optional[str] = None
    device_protocol: Optional[str] = None
    manufacturer: Optional[str] = None
    serial: Optional[str] = None
    speed: Optional[str] = None


class USBScanner:
    """USB/OTG device scanning and inspection."""
    
    def __init__(self):
        self.has_termux_usb = shutil.which("termux-usb") is not None
        self.has_lsusb = shutil.which("lsusb") is not None
    
    async def scan(self, options: Dict = None) -> Dict[str, Any]:
        """Scan USB/OTG devices."""
        options = options or {}
        
        devices = []
        
        # Try Termux:API
        if self.has_termux_usb:
            devices = await self._scan_termux_usb()
        
        # Fallback to lsusb
        if not devices and self.has_lsusb:
            devices = await self._scan_lsusb()
        
        # Also check sysfs
        sysfs_devices = await self._scan_sysfs()
        for sd in sysfs_devices:
            if not any(d.bus == sd.bus and d.device == sd.device for d in devices):
                devices.append(sd)
        
        return {
            "devices": [asdict(d) for d in devices],
            "scanners": {
                "termux_usb": self.has_termux_usb,
                "lsusb": self.has_lsusb
            },
            "count": len(devices),
            "timestamp": datetime.now().isoformat()
        }
    
    async def _scan_termux_usb(self) -> List[USBDevice]:
        """Scan using termux-usb."""
        devices = []
        try:
            proc = await asyncio.create_subprocess_exec(
                "termux-usb", "-l",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=5)
            if proc.returncode == 0:
                data = json.loads(stdout.decode())
                for item in data:
                    devices.append(USBDevice(
                        bus=str(item.get("bus", "")),
                        device=str(item.get("device", "")),
                        vendor_id=f"{item.get('vendor_id', 0):04x}",
                        product_id=f"{item.get('product_id', 0):04x}",
                        vendor_name=item.get("vendor_name"),
                        product_name=item.get("product_name"),
                        device_class=str(item.get("device_class", "")),
                        manufacturer=item.get("manufacturer"),
                        serial=item.get("serial")
                    ))
        except:
            pass
        return devices
    
    async def _scan_lsusb(self) -> List[USBDevice]:
        """Scan using lsusb."""
        devices = []
        try:
            proc = await asyncio.create_subprocess_exec(
                "lsusb", "-v",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10)
            if proc.returncode == 0:
                # Parse lsusb -v output (simplified)
                current = {}
                for line in stdout.decode().split("\n"):
                    line = line.strip()
                    if line.startswith("Bus "):
                        if current:
                            devices.append(self._parse_lsusb_device(current))
                        parts = line.split()
                        current = {"bus": parts[1], "device": parts[3].rstrip(":")}
                    elif ":" in line and current:
                        key, val = line.split(":", 1)
                        current[key.strip()] = val.strip()
                if current:
                    devices.append(self._parse_lsusb_device(current))
        except:
            pass
        return devices
    
    def _parse_lsusb_device(self, data: Dict) -> USBDevice:
        """Parse lsusb device data."""
        return USBDevice(
            bus=data.get("bus", ""),
            device=data.get("device", ""),
            vendor_id=data.get("idVendor", ""),
            product_id=data.get("idProduct", ""),
            vendor_name=data.get("Manufacturer"),
            product_name=data.get("Product"),
            device_class=data.get("bDeviceClass"),
            device_subclass=data.get("bDeviceSubClass"),
            device_protocol=data.get("bDeviceProtocol"),
            manufacturer=data.get("Manufacturer"),
            serial=data.get("iSerial"),
            speed=data.get("bMaxPacketSize0")
        )
    
    async def _scan_sysfs(self) -> List[USBDevice]:
        """Scan USB devices via sysfs."""
        devices = []
        try:
            proc = await asyncio.create_subprocess_exec(
                "find", "/sys/bus/usb/devices", "-maxdepth", "1", "-name", "*:*",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await proc.communicate()
            if proc.returncode == 0:
                for path in stdout.decode().strip().split("\n"):
                    if not path:
                        continue
                    dev = await self._read_sysfs_device(path)
                    if dev:
                        devices.append(dev)
        except:
            pass
        return devices
    
    async def _read_sysfs_device(self, path: str) -> Optional[USBDevice]:
        """Read USB device info from sysfs."""
        try:
            def read_file(fname):
                try:
                    with open(f"{path}/{fname}", "r") as f:
                        return f.read().strip()
                except:
                    return None
            
            busnum = read_file("busnum")
            devnum = read_file("devnum")
            id_vendor = read_file("idVendor")
            id_product = read_file("idProduct")
            manufacturer = read_file("manufacturer")
            product = read_file("product")
            serial = read_file("serial")
            
            if busnum and devnum:
                return USBDevice(
                    bus=busnum,
                    device=devnum,
                    vendor_id=id_vendor or "",
                    product_id=id_product or "",
                    vendor_name=manufacturer,
                    product_name=product,
                    serial=serial
                )
        except:
            pass
        return None
    
    async def device_info(self, device_path: str, options: Dict = None) -> Dict[str, Any]:
        """Get detailed USB device info."""
        # device_path can be bus:device or sysfs path
        return {
            "device_path": device_path,
            "note": "Detailed USB info requires lsusb -v or termux-usb",
            "timestamp": datetime.now().isoformat()
        }


async def main():
    scanner = USBScanner()
    result = await scanner.scan()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())