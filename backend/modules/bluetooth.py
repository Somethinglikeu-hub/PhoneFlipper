#!/usr/bin/env python3
"""
Bluetooth/BLE scanning module for PhoneFlipper.
"""

import asyncio
import json
import shutil
import subprocess
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class BluetoothDevice:
    address: str
    name: Optional[str] = None
    rssi: Optional[int] = None
    device_class: Optional[str] = None
    services: List[str] = None
    paired: bool = False
    last_seen: str = None


class BluetoothScanner:
    """Bluetooth and BLE device scanning."""
    
    def __init__(self):
        self.has_termux_api = shutil.which("termux-bluetooth-scan") is not None
        self.has_bluetoothctl = shutil.which("bluetoothctl") is not None
    
    async def scan(self, options: Dict = None) -> Dict[str, Any]:
        """Scan for Bluetooth/BLE devices."""
        options = options or {}
        duration = options.get("duration", 10)
        
        devices = []
        
        # Try Termux:API first
        if self.has_termux_api:
            devices = await self._scan_termux_api(duration)
        
        # Fallback to bluetoothctl
        if not devices and self.has_bluetoothctl:
            devices = await self._scan_bluetoothctl(duration)
        
        return {
            "devices": [asdict(d) for d in devices],
            "scanner": "termux_api" if self.has_termux_api else "bluetoothctl" if self.has_bluetoothctl else "none",
            "count": len(devices),
            "timestamp": datetime.now().isoformat()
        }
    
    async def _scan_termux_api(self, duration: int) -> List[BluetoothDevice]:
        """Scan using termux-bluetooth-scan."""
        devices = []
        try:
            proc = await asyncio.create_subprocess_exec(
                "termux-bluetooth-scan", "-t", str(duration),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=duration + 5)
            if proc.returncode == 0:
                data = json.loads(stdout.decode())
                for item in data:
                    devices.append(BluetoothDevice(
                        address=item.get("address", ""),
                        name=item.get("name"),
                        rssi=item.get("rssi"),
                        device_class=item.get("class"),
                        last_seen=datetime.now().isoformat()
                    ))
        except Exception as e:
            pass
        return devices
    
    async def _scan_bluetoothctl(self, duration: int) -> List[BluetoothDevice]:
        """Scan using bluetoothctl."""
        devices = []
        try:
            # Start scan
            proc = await asyncio.create_subprocess_exec(
                "bluetoothctl", "--timeout", str(duration), "scan", "on",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await asyncio.sleep(duration + 1)
            
            # Get devices
            proc = await asyncio.create_subprocess_exec(
                "bluetoothctl", "devices",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await proc.communicate()
            if proc.returncode == 0:
                for line in stdout.decode().strip().split("\n"):
                    if line.startswith("Device "):
                        parts = line.split(" ", 2)
                        if len(parts) >= 3:
                            devices.append(BluetoothDevice(
                                address=parts[1],
                                name=parts[2],
                                last_seen=datetime.now().isoformat()
                            ))
        except:
            pass
        return devices
    
    async def device_info(self, address: str, options: Dict = None) -> Dict[str, Any]:
        """Get detailed info for a Bluetooth device."""
        options = options or {}
        
        info = {"address": address}
        
        if self.has_bluetoothctl:
            try:
                proc = await asyncio.create_subprocess_exec(
                    "bluetoothctl", "info", address,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=5)
                if proc.returncode == 0:
                    for line in stdout.decode().strip().split("\n"):
                        if "\t" in line:
                            key, val = line.split("\t", 1)
                            info[key.strip()] = val.strip()
            except:
                pass
        
        return {
            "device_info": info,
            "timestamp": datetime.now().isoformat()
        }


async def main():
    scanner = BluetoothScanner()
    result = await scanner.scan({"duration": 5})
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())