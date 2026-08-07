#!/usr/bin/env python3
"""
Android sensors/device information module for PhoneFlipper.
"""

import asyncio
import json
import shutil
import subprocess
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class Sensor:
    name: str
    vendor: Optional[str] = None
    version: Optional[int] = None
    type: Optional[int] = None
    max_range: Optional[float] = None
    resolution: Optional[float] = None
    power: Optional[float] = None
    min_delay: Optional[int] = None
    values: List[float] = None


class SensorScanner:
    """Android sensor scanning and reading."""
    
    def __init__(self):
        self.has_termux_sensor = shutil.which("termux-sensor") is not None
    
    async def list_sensors(self, options: Dict = None) -> Dict[str, Any]:
        """List available sensors."""
        options = options or {}
        
        sensors = []
        if self.has_termux_sensor:
            sensors = await self._list_termux_sensors()
        
        return {
            "sensors": [asdict(s) for s in sensors],
            "termux_api_available": self.has_termux_sensor,
            "count": len(sensors),
            "timestamp": datetime.now().isoformat()
        }
    
    async def _list_termux_sensors(self) -> List[Sensor]:
        """List sensors via termux-sensor."""
        sensors = []
        try:
            proc = await asyncio.create_subprocess_exec(
                "termux-sensor", "-l",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=5)
            if proc.returncode == 0:
                data = json.loads(stdout.decode())
                for item in data:
                    sensors.append(Sensor(
                        name=item.get("name", ""),
                        vendor=item.get("vendor"),
                        version=item.get("version"),
                        type=item.get("type"),
                        max_range=item.get("maxRange"),
                        resolution=item.get("resolution"),
                        power=item.get("power"),
                        min_delay=item.get("minDelay")
                    ))
        except:
            pass
        return sensors
    
    async def read_sensor(self, sensor_name: str, options: Dict = None) -> Dict[str, Any]:
        """Read sensor data."""
        options = options or {}
        samples = options.get("samples", 1)
        delay = options.get("delay", 100000)  # microseconds
        
        if not self.has_termux_sensor:
            return {"error": "termux-sensor not available", "values": []}
        
        values = []
        try:
            proc = await asyncio.create_subprocess_exec(
                "termux-sensor", "-s", sensor_name, "-n", str(samples), "-d", str(delay),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10)
            if proc.returncode == 0:
                data = json.loads(stdout.decode())
                for item in data:
                    if "values" in item:
                        values.extend(item["values"])
        except Exception as e:
            return {"error": str(e), "values": []}
        
        return {
            "sensor": sensor_name,
            "values": values,
            "samples": len(values),
            "timestamp": datetime.now().isoformat()
        }


async def main():
    scanner = SensorScanner()
    result = await scanner.list_sensors()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())