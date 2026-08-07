#!/usr/bin/env python3
"""
Clipboard/text utilities module for PhoneFlipper.
"""

import asyncio
import json
import shutil
import subprocess
from typing import Dict, Any, Optional
from datetime import datetime


class ClipboardManager:
    """Clipboard management via Termux:API."""
    
    def __init__(self):
        self.has_get = shutil.which("termux-clipboard-get") is not None
        self.has_set = shutil.which("termux-clipboard-set") is not None
    
    async def get(self) -> Dict[str, Any]:
        """Get clipboard content."""
        if not self.has_get:
            return {"error": "termux-clipboard-get not available", "content": ""}
        
        try:
            proc = await asyncio.create_subprocess_exec(
                "termux-clipboard-get",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=5)
            
            if proc.returncode == 0:
                content = stdout.decode()
                return {
                    "content": content,
                    "length": len(content),
                    "timestamp": datetime.now().isoformat()
                }
            else:
                return {"error": stderr.decode(), "content": ""}
        except Exception as e:
            return {"error": str(e), "content": ""}
    
    async def set(self, content: str) -> Dict[str, Any]:
        """Set clipboard content."""
        if not self.has_set:
            return {"error": "termux-clipboard-set not available", "success": False}
        
        try:
            proc = await asyncio.create_subprocess_exec(
                "termux-clipboard-set", content,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=5)
            
            return {
                "success": proc.returncode == 0,
                "length": len(content),
                "error": stderr.decode() if proc.returncode != 0 else None,
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            return {"error": str(e), "success": False}


async def main():
    manager = ClipboardManager()
    
    # Test get
    result = await manager.get()
    print("Get:", json.dumps(result, indent=2))
    
    # Test set
    result = await manager.set("Hello from PhoneFlipper!")
    print("Set:", json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())