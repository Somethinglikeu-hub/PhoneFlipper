#!/usr/bin/env python3
"""
QR/barcode utilities module for PhoneFlipper.
"""

import asyncio
import base64
import io
import json
import shutil
import subprocess
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime

import qrcode
from PIL import Image


@dataclass
class QRCodeResult:
    content: str
    image_base64: Optional[str] = None
    format: str = "QR"
    version: Optional[int] = None
    error_correction: str = "M"


class QRScanner:
    """QR code generation and scanning."""
    
    def __init__(self):
        self.has_termux_camera = shutil.which("termux-camera-photo") is not None
    
    async def generate(self, content: str, options: Dict = None) -> Dict[str, Any]:
        """Generate QR code."""
        options = options or {}
        
        version = options.get("version")
        error_correction = options.get("error_correction", "M")
        box_size = options.get("box_size", 10)
        border = options.get("border", 4)
        fill_color = options.get("fill_color", "black")
        back_color = options.get("back_color", "white")
        output_format = options.get("format", "base64")  # base64, svg, ascii
        
        try:
            ec_map = {
                "L": qrcode.constants.ERROR_CORRECT_L,
                "M": qrcode.constants.ERROR_CORRECT_M,
                "Q": qrcode.constants.ERROR_CORRECT_Q,
                "H": qrcode.constants.ERROR_CORRECT_H,
            }
            
            qr = qrcode.QRCode(
                version=version,
                error_correction=ec_map.get(error_correction, qrcode.constants.ERROR_CORRECT_M),
                box_size=box_size,
                border=border,
            )
            qr.add_data(content)
            qr.make(fit=True)
            
            img = qr.make_image(fill_color=fill_color, back_color=back_color)
            
            result = {
                "content": content,
                "version": qr.version,
                "error_correction": error_correction,
                "size": f"{img.width}x{img.height}",
                "timestamp": datetime.now().isoformat()
            }
            
            if output_format == "base64":
                buffered = io.BytesIO()
                img.save(buffered, format="PNG")
                result["image_base64"] = base64.b64encode(buffered.getvalue()).decode()
                result["mime_type"] = "image/png"
            elif output_format == "svg":
                # SVG generation would need qrcode.svg module
                result["error"] = "SVG format not implemented yet"
            elif output_format == "ascii":
                result["ascii"] = self._qr_to_ascii(qr.get_matrix())
            
            return result
        except Exception as e:
            return {"error": str(e), "content": content}
    
    def _qr_to_ascii(self, matrix: List[List[bool]]) -> str:
        """Convert QR matrix to ASCII art."""
        lines = []
        for row in matrix:
            line = "".join("██" if cell else "  " for cell in row)
            lines.append(line)
        return "\n".join(lines)
    
    async def scan(self, options: Dict = None) -> Dict[str, Any]:
        """Scan QR code from camera or image."""
        options = options or {}
        
        if not self.has_termux_camera:
            return {
                "error": "termux-camera-photo not available",
                "note": "QR scanning requires Termux:API with camera permission"
            }
        
        try:
            # Take photo
            proc = await asyncio.create_subprocess_exec(
                "termux-camera-photo", "-c", "0", "/data/data/com.termux/files/home/qr_scan.jpg",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=10)
            
            if proc.returncode != 0:
                return {"error": "Failed to take photo", "stderr": stderr.decode()}
            
            # Would need a QR decoder library like zbar or opencv
            # For now, return the image path
            return {
                "image_path": "/data/data/com.termux/files/home/qr_scan.jpg",
                "note": "QR decoding requires additional libraries (zbar, opencv)",
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            return {"error": str(e)}


async def main():
    scanner = QRScanner()
    
    # Test generation
    result = await scanner.generate("https://github.com/PhoneFlipper", {"format": "base64"})
    print("Generation:", json.dumps({k: v for k, v in result.items() if k != "image_base64"}, indent=2))
    
    # Test ASCII
    result = await scanner.generate("Hello World", {"format": "ascii"})
    print("ASCII:\n", result.get("ascii", ""))


if __name__ == "__main__":
    asyncio.run(main())