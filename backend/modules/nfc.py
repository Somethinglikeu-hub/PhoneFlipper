#!/usr/bin/env python3
"""
NFC tag reading/inspection module for PhoneFlipper.
"""

import asyncio
import json
import shutil
import subprocess
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class NFCTag:
    id: str
    type: Optional[str] = None
    tech: List[str] = None
    payload: Optional[str] = None
    ndef_records: List[Dict] = None
    last_seen: str = None


class NFCScanner:
    """NFC tag scanning and inspection."""
    
    def __init__(self):
        self.has_termux_nfc = shutil.which("termux-nfc") is not None
    
    async def scan(self, options: Dict = None) -> Dict[str, Any]:
        """Scan for NFC tags."""
        options = options or {}
        
        tags = []
        
        if self.has_termux_nfc:
            tags = await self._scan_termux_nfc(options)
        
        return {
            "tags": [asdict(t) for t in tags],
            "scanner": "termux_api" if self.has_termux_nfc else "none",
            "count": len(tags),
            "timestamp": datetime.now().isoformat()
        }
    
    async def _scan_termux_nfc(self, options: Dict) -> List[NFCTag]:
        """Scan using termux-nfc."""
        tags = []
        try:
            # termux-nfc reads a tag when tapped
            proc = await asyncio.create_subprocess_exec(
                "termux-nfc", "-t", str(options.get("timeout", 10)),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=options.get("timeout", 10) + 5)
            if proc.returncode == 0 and stdout.decode().strip():
                data = json.loads(stdout.decode())
                tags.append(NFCTag(
                    id=data.get("id", ""),
                    type=data.get("type"),
                    tech=data.get("tech", []),
                    payload=data.get("payload"),
                    ndef_records=data.get("ndef_records", []),
                    last_seen=datetime.now().isoformat()
                ))
        except Exception as e:
            pass
        return tags
    
    async def tag_info(self, tag_id: str, options: Dict = None) -> Dict[str, Any]:
        """Get NFC tag information."""
        # NFC tags are read on-demand, so we just return what we have
        return {
            "tag_id": tag_id,
            "note": "NFC tags are read on tap. Use scan endpoint to read a tag.",
            "timestamp": datetime.now().isoformat()
        }


async def main():
    scanner = NFCScanner()
    result = await scanner.scan({"timeout": 5})
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())