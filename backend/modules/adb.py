#!/usr/bin/env python3
"""
ADB/device diagnostics module for PhoneFlipper.
"""

import asyncio
import json
import shutil
import subprocess
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class ADBDevice:
    serial: str
    state: str
    model: Optional[str] = None
    product: Optional[str] = None
    device: Optional[str] = None
    transport_id: Optional[str] = None


class ADBScanner:
    """ADB device management and diagnostics."""
    
    def __init__(self):
        self.has_adb = shutil.which("adb") is not None
    
    async def list_devices(self, options: Dict = None) -> Dict[str, Any]:
        """List ADB devices."""
        options = options or {}
        
        devices = []
        if self.has_adb:
            devices = await self._get_devices()
        
        return {
            "devices": [asdict(d) for d in devices],
            "adb_available": self.has_adb,
            "count": len(devices),
            "timestamp": datetime.now().isoformat()
        }
    
    async def _get_devices(self) -> List[ADBDevice]:
        """Get ADB device list."""
        devices = []
        try:
            proc = await asyncio.create_subprocess_exec(
                "adb", "devices", "-l",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=5)
            if proc.returncode == 0:
                lines = stdout.decode().strip().split("\n")[1:]
                for line in lines:
                    if not line.strip():
                        continue
                    parts = line.split()
                    if len(parts) >= 2:
                        serial = parts[0]
                        state = parts[1]
                        device = ADBDevice(serial=serial, state=state)
                        # Parse additional info
                        for part in parts[2:]:
                            if part.startswith("model:"):
                                device.model = part[6:]
                            elif part.startswith("product:"):
                                device.product = part[8:]
                            elif part.startswith("device:"):
                                device.device = part[7:]
                            elif part.startswith("transport_id:"):
                                device.transport_id = part[13:]
                        devices.append(device)
        except:
            pass
        return devices
    
    async def shell(self, command: str, options: Dict = None) -> Dict[str, Any]:
        """Execute ADB shell command."""
        options = options or {}
        serial = options.get("serial")
        
        if not self.has_adb:
            return {"error": "ADB not available", "success": False}
        
        try:
            cmd = ["adb"]
            if serial:
                cmd.extend(["-s", serial])
            cmd.extend(["shell", command])
            
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=options.get("timeout", 30))
            
            return {
                "command": command,
                "serial": serial,
                "stdout": stdout.decode(),
                "stderr": stderr.decode(),
                "returncode": proc.returncode,
                "success": proc.returncode == 0,
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            return {"error": str(e), "success": False}
    
    async def get_info(self, options: Dict = None) -> Dict[str, Any]:
        """Get device info via ADB."""
        options = options or {}
        serial = options.get("serial")
        
        if not self.has_adb:
            return {"error": "ADB not available"}
        
        info = {}
        
        # Get various properties
        props = [
            "ro.product.model", "ro.product.brand", "ro.product.name",
            "ro.build.version.release", "ro.build.version.sdk",
            "ro.build.id", "ro.serialno", "ro.product.cpu.abi",
            "ro.hardware", "ro.revision", "ro.bootloader"
        ]
        
        for prop in props:
            result = await self.shell(f"getprop {prop}", options)
            if result.get("success"):
                info[prop] = result.get("stdout", "").strip()
        
        # Battery info
        battery = await self.shell("dumpsys battery", options)
        if battery.get("success"):
            info["battery"] = battery.get("stdout", "")
        
        # Memory info
        mem = await self.shell("cat /proc/meminfo", options)
        if mem.get("success"):
            info["memory"] = mem.get("stdout", "")
        
        # CPU info
        cpu = await self.shell("cat /proc/cpuinfo", options)
        if cpu.get("success"):
            info["cpu"] = cpu.get("stdout", "")
        
        return {
            "serial": serial,
            "properties": info,
            "timestamp": datetime.now().isoformat()
        }


async def main():
    scanner = ADBScanner()
    result = await scanner.list_devices()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())