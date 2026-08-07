#!/usr/bin/env python3
"""
IR transmit/remote support module for PhoneFlipper.
"""

import asyncio
import json
import shutil
import subprocess
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class IRCode:
    name: str
    frequency: int
    pattern: List[int]
    protocol: Optional[str] = None


class IRScanner:
    """IR transmitter and frequency detection."""
    
    def __init__(self):
        self.has_transmit = shutil.which("termux-infrared-transmit") is not None
        self.has_frequencies = shutil.which("termux-infrared-frequencies") is not None
    
    async def transmit(self, code_data: str, options: Dict = None) -> Dict[str, Any]:
        """Transmit IR signal."""
        options = options or {}
        
        if not self.has_transmit:
            return {"error": "termux-infrared-transmit not available", "success": False}
        
        try:
            # code_data can be a JSON string or a preset name
            try:
                code = json.loads(code_data)
                pattern = code.get("pattern", [])
                frequency = code.get("frequency", 38000)
            except json.JSONDecodeError:
                # Treat as preset name - would need a database
                return {"error": "Custom IR codes must be JSON with pattern and frequency", "success": False}
            
            # Convert pattern to space-separated string for termux-infrared-transmit
            pattern_str = " ".join(str(x) for x in pattern)
            
            proc = await asyncio.create_subprocess_exec(
                "termux-infrared-transmit", "-f", str(frequency), pattern_str,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=10)
            
            return {
                "success": proc.returncode == 0,
                "frequency": frequency,
                "pattern_length": len(pattern),
                "output": stdout.decode(),
                "error": stderr.decode() if proc.returncode != 0 else None,
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            return {"error": str(e), "success": False}
    
    async def get_frequencies(self) -> Dict[str, Any]:
        """Get supported IR frequencies."""
        if not self.has_frequencies:
            return {"error": "termux-infrared-frequencies not available", "frequencies": []}
        
        try:
            proc = await asyncio.create_subprocess_exec(
                "termux-infrared-frequencies",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=5)
            
            if proc.returncode == 0:
                # Parse output - typically space-separated frequencies
                freqs = [int(x) for x in stdout.decode().strip().split() if x.isdigit()]
                return {
                    "frequencies": freqs,
                    "default": 38000,
                    "timestamp": datetime.now().isoformat()
                }
            else:
                return {"error": stderr.decode(), "frequencies": [38000, 40000, 56000]}
        except Exception as e:
            return {"error": str(e), "frequencies": [38000, 40000, 56000]}


async def main():
    scanner = IRScanner()
    result = await scanner.get_frequencies()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())