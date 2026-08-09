#!/usr/bin/env python3
"""
Advanced IR module for PhoneFlipper.
IR universal remote database, custom remote creator, macros/sequences, favorites, IR receiver support via ESP32.
"""

import asyncio
import json
import shutil
import subprocess
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict, field
from datetime import datetime
from enum import Enum


class IRProtocol(Enum):
    """Known IR protocols."""
    NEC = "nec"
    RC5 = "rc5"
    RC6 = "rc6"
    SONY = "sony"
    SAMSUNG = "samsung"
    LG = "lg"
    JVC = "jvc"
    PANASONIC = "panasonic"
    SHARP = "sharp"
    MITSUBISHI = "mitsubishi"
    DAIKIN = "daikin"
    FUJITSU = "fujitsu"
    GREE = "gree"
    HAIER = "haier"
    TCL = "tcl"
    HAIER_AC = "haier_ac"
    RAW = "raw"


@dataclass
class IRCode:
    """IR code with metadata."""
    name: str
    protocol: str
    frequency: int
    pattern: List[int]  # Microseconds: mark, space, mark, space...
    address: Optional[int] = None
    command: Optional[int] = None
    bits: Optional[int] = None
    repeat: Optional[List[int]] = None
    description: str = ""
    category: str = "custom"  # tv, ac, audio, fan, light, custom


@dataclass
class IRMacro:
    """Sequence of IR codes with delays."""
    name: str
    steps: List[Dict[str, Any]]  # {code_name, delay_ms, repeat}
    description: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class IRFavorite:
    """Favorite IR code for quick access."""
    code_name: str
    label: str
    icon: str = "remote"
    order: int = 0


class IRDatabase:
    """Built-in IR code database."""
    
    # Common IR codes (simplified - real implementation would have full database)
    BUILTIN_CODES = {
        "tv_power": IRCode(
            name="TV Power",
            protocol="nec",
            frequency=38000,
            pattern=[9000, 4500, 560, 560, 560, 1690, 560, 560, 560, 1690, 560, 560, 560, 560, 560, 1690, 560, 560, 560, 560, 560, 560, 560, 1690, 560, 1690, 560, 560, 560, 1690, 560, 1690, 560, 560, 560, 560, 560, 1690, 560, 560, 560, 560, 560, 1690, 560, 560, 560, 560, 560],
            address=0x00FF,
            command=0x00FF,
            bits=32,
            description="Generic TV power toggle",
            category="tv"
        ),
        "tv_volume_up": IRCode(
            name="TV Volume Up",
            protocol="nec",
            frequency=38000,
            pattern=[9000, 4500, 560, 560, 560, 1690, 560, 560, 560, 1690, 560, 560, 560, 560, 560, 1690, 560, 560, 560, 560, 560, 560, 560, 1690, 560, 1690, 560, 560, 560, 1690, 560, 1690, 560, 560, 560, 560, 560, 1690, 560, 560, 560, 560, 560, 1690, 560, 560, 560, 560, 560],
            address=0x00FF,
            command=0x00FF,
            bits=32,
            description="Generic TV volume up",
            category="tv"
        ),
        "ac_power": IRCode(
            name="AC Power",
            protocol="daikin",
            frequency=38000,
            pattern=[3400, 1700, 450, 1250, 450, 400, 450, 400, 450, 1250, 450, 400, 450, 400, 450, 400, 450, 400, 450, 1250, 450, 1250, 450, 400, 450, 1250, 450, 400, 450, 400, 450, 400, 450, 400, 450, 1250, 450, 1250, 450, 1250, 450, 1250, 450, 1250, 450, 400, 450, 1250, 450, 400, 450, 400, 450, 400, 450, 1250, 450, 1250, 450, 400, 450],
            description="Generic AC power toggle (Daikin protocol)",
            category="ac"
        ),
    }
    
    # Protocol timing specifications (microseconds)
    PROTOCOL_SPECS = {
        IRProtocol.NEC: {
            "header_mark": 9000, "header_space": 4500,
            "bit_mark": 560, "one_space": 1690, "zero_space": 560,
            "repeat_mark": 9000, "repeat_space": 2250,
            "bits": 32
        },
        IRProtocol.RC5: {
            "bit_mark": 889, "bit_space": 889,
            "bits": 14
        },
        IRProtocol.RC6: {
            "header_mark": 2666, "header_space": 889,
            "bit_mark": 444, "bit_space": 444,
            "bits": 20
        },
        IRProtocol.SONY: {
            "header_mark": 2400, "header_space": 600,
            "bit_mark": 600, "one_space": 1200, "zero_space": 600,
            "bits": 12
        },
        IRProtocol.SAMSUNG: {
            "header_mark": 4500, "header_space": 4500,
            "bit_mark": 560, "one_space": 1690, "zero_space": 560,
            "bits": 32
        },
        IRProtocol.LG: {
            "header_mark": 9000, "header_space": 4500,
            "bit_mark": 560, "one_space": 1690, "zero_space": 560,
            "bits": 28
        },
    }


class IRAdvanced:
    """Advanced IR transmitter with database, macros, and ESP32 receiver support."""
    
    def __init__(self):
        self.has_transmit = shutil.which("termux-infrared-transmit") is not None
        self.has_frequencies = shutil.which("termux-infrared-frequencies") is not None
        self.custom_codes: Dict[str, IRCode] = {}
        self.macros: Dict[str, IRMacro] = {}
        self.favorites: Dict[str, IRFavorite] = {}
        self.db = IRDatabase()
        self._load_persistent_data()
    
    def _load_persistent_data(self):
        """Load custom codes, macros, favorites from storage."""
        # In a real implementation, load from JSON files
        pass
    
    def _save_persistent_data(self):
        """Save custom codes, macros, favorites to storage."""
        pass
    
    # ==================== Frequency & Hardware ====================
    
    async def get_frequencies(self) -> Dict[str, Any]:
        """Get supported IR frequencies."""
        if not self.has_frequencies:
            return {
                "error": "termux-infrared-frequencies not available",
                "frequencies": [38000, 40000, 56000],
                "default": 38000
            }
        
        try:
            proc = await asyncio.create_subprocess_exec(
                "termux-infrared-frequencies",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=5)
            
            if proc.returncode == 0:
                freqs = [int(x) for x in stdout.decode().strip().split() if x.isdigit()]
                return {
                    "frequencies": freqs or [38000, 40000, 56000],
                    "default": 38000,
                    "timestamp": datetime.now().isoformat()
                }
            else:
                return {"error": stderr.decode(), "frequencies": [38000, 40000, 56000]}
        except Exception as e:
            return {"error": str(e), "frequencies": [38000, 40000, 56000]}
    
    # ==================== Transmit ====================
    
    async def transmit(self, code_data: str, options: Dict = None) -> Dict[str, Any]:
        """Transmit IR signal from code name, JSON, or raw pattern."""
        options = options or {}
        
        if not self.has_transmit:
            return {"error": "termux-infrared-transmit not available", "success": False}
        
        try:
            # Parse input
            code = await self._resolve_code(code_data)
            if not code:
                return {"error": f"Code not found: {code_data}", "success": False}
            
            pattern = code.pattern
            frequency = code.frequency
            repeat = options.get("repeat", 1)
            
            # Convert pattern to space-separated string
            pattern_str = " ".join(str(x) for x in pattern)
            
            results = []
            for i in range(repeat):
                proc = await asyncio.create_subprocess_exec(
                    "termux-infrared-transmit", "-f", str(frequency), pattern_str,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=10)
                
                results.append({
                    "attempt": i + 1,
                    "success": proc.returncode == 0,
                    "output": stdout.decode(),
                    "error": stderr.decode() if proc.returncode != 0 else None
                })
                
                if repeat > 1:
                    await asyncio.sleep(0.1)  # Small delay between repeats
            
            return {
                "success": all(r["success"] for r in results),
                "code_name": code.name,
                "protocol": code.protocol,
                "frequency": frequency,
                "pattern_length": len(pattern),
                "repeat_count": repeat,
                "results": results,
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            return {"error": str(e), "success": False}
    
    async def transmit_raw(self, pattern: List[int], frequency: int = 38000, repeat: int = 1) -> Dict[str, Any]:
        """Transmit raw IR pattern."""
        if not self.has_transmit:
            return {"error": "termux-infrared-transmit not available", "success": False}
        
        try:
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
    
    async def _resolve_code(self, code_data: str) -> Optional[IRCode]:
        """Resolve code from name, JSON, or built-in database."""
        # Try JSON first
        try:
            data = json.loads(code_data)
            return IRCode(**data)
        except json.JSONDecodeError:
            pass
        
        # Try built-in database
        if code_data in self.db.BUILTIN_CODES:
            return self.db.BUILTIN_CODES[code_data]
        
        # Try custom codes
        if code_data in self.custom_codes:
            return self.custom_codes[code_data]
        
        return None
    
    # ==================== Code Management ====================
    
    async def add_code(self, code: IRCode) -> Dict[str, Any]:
        """Add a custom IR code."""
        self.custom_codes[code.name] = code
        self._save_persistent_data()
        return {"success": True, "code_name": code.name}
    
    async def delete_code(self, name: str) -> Dict[str, Any]:
        """Delete a custom IR code."""
        if name in self.custom_codes:
            del self.custom_codes[name]
            self._save_persistent_data()
            return {"success": True, "code_name": name}
        return {"error": f"Code not found: {name}"}
    
    async def list_codes(self, category: Optional[str] = None) -> Dict[str, Any]:
        """List all available IR codes."""
        all_codes = {}
        all_codes.update(self.db.BUILTIN_CODES)
        all_codes.update(self.custom_codes)
        
        if category:
            all_codes = {k: v for k, v in all_codes.items() if v.category == category}
        
        return {
            "codes": [asdict(c) for c in all_codes.values()],
            "count": len(all_codes),
            "builtin_count": len(self.db.BUILTIN_CODES),
            "custom_count": len(self.custom_codes)
        }
    
    async def get_code(self, name: str) -> Dict[str, Any]:
        """Get a specific IR code."""
        # Check built-in
        if name in self.db.BUILTIN_CODES:
            return {"code": asdict(self.db.BUILTIN_CODES[name]), "source": "builtin"}
        
        # Check custom
        if name in self.custom_codes:
            return {"code": asdict(self.custom_codes[name]), "source": "custom"}
        
        return {"error": f"Code not found: {name}"}
    
    # ==================== Protocol Encoding/Decoding ====================
    
    def encode_nec(self, address: int, command: int, repeat: bool = False) -> List[int]:
        """Encode NEC protocol."""
        spec = self.db.PROTOCOL_SPECS[IRProtocol.NEC]
        pattern = []
        
        if repeat:
            pattern.extend([spec["repeat_mark"], spec["repeat_space"]])
        else:
            pattern.extend([spec["header_mark"], spec["header_space"]])
            
            # 32 bits: address (16) + ~address (16) + command (16) + ~command (16)
            # But NEC uses 8-bit address + 8-bit command + inverses
            data = ((address & 0xFF) << 24) | ((~address & 0xFF) << 16) | ((command & 0xFF) << 8) | (~command & 0xFF)
            
            for i in range(32):
                bit = (data >> (31 - i)) & 1
                pattern.append(spec["bit_mark"])
                pattern.append(spec["one_space"] if bit else spec["zero_space"])
        
        return pattern
    
    def encode_rc5(self, address: int, command: int, toggle: int = 0) -> List[int]:
        """Encode RC5 protocol."""
        spec = self.db.PROTOCOL_SPECS[IRProtocol.RC5]
        pattern = []
        
        # RC5: 2 start bits + 1 toggle + 5 address + 6 command = 14 bits
        data = (0b11 << 12) | ((toggle & 1) << 11) | ((address & 0x1F) << 6) | (command & 0x3F)
        
        for i in range(14):
            bit = (data >> (13 - i)) & 1
            # RC5 uses Manchester encoding
            if bit:
                pattern.extend([spec["bit_mark"], spec["bit_space"]])  # 1 = high then low
            else:
                pattern.extend([spec["bit_space"], spec["bit_mark"]])  # 0 = low then high
        
        return pattern
    
    def encode_sony(self, address: int, command: int, bits: int = 12) -> List[int]:
        """Encode Sony SIRC protocol."""
        spec = self.db.PROTOCOL_SPECS[IRProtocol.SONY]
        pattern = [spec["header_mark"], spec["header_space"]]
        
        # Address + command (typically 5+7 or 8+4 or 7+5 bits)
        data = (address << (bits - 5)) | (command & 0x7F)  # Simplified
        
        for i in range(bits):
            bit = (data >> (bits - 1 - i)) & 1
            pattern.append(spec["bit_mark"])
            pattern.append(spec["one_space"] if bit else spec["zero_space"])
        
        return pattern
    
    def decode_raw_timing(self, pattern: List[int]) -> Dict[str, Any]:
        """Analyze raw timing and guess protocol."""
        if len(pattern) < 4:
            return {"protocol": "unknown", "reason": "Too few pulses"}
        
        # Find header (longest mark)
        max_mark_idx = max(range(0, len(pattern), 2), key=lambda i: pattern[i] if i < len(pattern) else 0)
        header_mark = pattern[max_mark_idx]
        header_space = pattern[max_mark_idx + 1] if max_mark_idx + 1 < len(pattern) else 0
        
        results = {
            "header_mark": header_mark,
            "header_space": header_space,
            "total_pulses": len(pattern),
            "duration_us": sum(pattern),
            "possible_protocols": []
        }
        
        # Match against known protocols
        for protocol, spec in self.db.PROTOCOL_SPECS.items():
            score = 0
            if "header_mark" in spec:
                if abs(header_mark - spec["header_mark"]) < 500:
                    score += 2
                if abs(header_space - spec["header_space"]) < 500:
                    score += 2
            
            if "bit_mark" in spec:
                # Check bit timings
                bit_marks = pattern[::2][1:]  # Skip header
                avg_mark = sum(bit_marks) / len(bit_marks) if bit_marks else 0
                if abs(avg_mark - spec["bit_mark"]) < 200:
                    score += 1
            
            if score > 2:
                results["possible_protocols"].append({
                    "protocol": protocol.value,
                    "confidence": score,
                    "spec": spec
                })
        
        results["possible_protocols"].sort(key=lambda x: x["confidence"], reverse=True)
        
        if results["possible_protocols"]:
            results["best_match"] = results["possible_protocols"][0]["protocol"]
        else:
            results["best_match"] = "unknown"
        
        return results
    
    # ==================== Macros ====================
    
    async def add_macro(self, macro: IRMacro) -> Dict[str, Any]:
        """Add an IR macro/sequence."""
        self.macros[macro.name] = macro
        self._save_persistent_data()
        return {"success": True, "macro_name": macro.name}
    
    async def delete_macro(self, name: str) -> Dict[str, Any]:
        """Delete a macro."""
        if name in self.macros:
            del self.macros[name]
            self._save_persistent_data()
            return {"success": True, "macro_name": name}
        return {"error": f"Macro not found: {name}"}
    
    async def list_macros(self) -> Dict[str, Any]:
        """List all macros."""
        return {
            "macros": [asdict(m) for m in self.macros.values()],
            "count": len(self.macros)
        }
    
    async def run_macro(self, name: str) -> Dict[str, Any]:
        """Execute a macro sequence."""
        if name not in self.macros:
            return {"error": f"Macro not found: {name}", "success": False}
        
        macro = self.macros[name]
        results = []
        
        for step in macro.steps:
            code_name = step.get("code_name")
            delay_ms = step.get("delay_ms", 100)
            repeat = step.get("repeat", 1)
            
            if code_name:
                result = await self.transmit(code_name, {"repeat": repeat})
                results.append({"step": code_name, "result": result})
            
            if delay_ms > 0:
                await asyncio.sleep(delay_ms / 1000)
        
        return {
            "success": all(r["result"].get("success", False) for r in results),
            "macro": name,
            "steps_executed": len(results),
            "results": results,
            "timestamp": datetime.now().isoformat()
        }
    
    # ==================== Favorites ====================
    
    async def add_favorite(self, favorite: IRFavorite) -> Dict[str, Any]:
        """Add a favorite IR code."""
        self.favorites[favorite.code_name] = favorite
        self._save_persistent_data()
        return {"success": True, "code_name": favorite.code_name}
    
    async def delete_favorite(self, code_name: str) -> Dict[str, Any]:
        """Remove a favorite."""
        if code_name in self.favorites:
            del self.favorites[code_name]
            self._save_persistent_data()
            return {"success": True, "code_name": code_name}
        return {"error": f"Favorite not found: {code_name}"}
    
    async def list_favorites(self) -> Dict[str, Any]:
        """List all favorites."""
        # Resolve code details
        favorites_with_codes = []
        for fav in self.favorites.values():
            code_info = await self.get_code(fav.code_name)
            if "code" in code_info:
                favorites_with_codes.append({
                    "favorite": asdict(fav),
                    "code": code_info["code"]
                })
        
        return {"favorites": favorites_with_codes, "count": len(favorites_with_codes)}
    
    # ==================== ESP32 IR Receiver ====================
    
    async def esp32_learn(self, options: Dict = None) -> Dict[str, Any]:
        """Learn IR code via ESP32 receiver (requires ESP32 companion)."""
        options = options or {}
        timeout = options.get("timeout", 10)
        
        # This would communicate with ESP32-S3 via USB serial or BLE
        # Placeholder for ESP32 companion protocol
        return {
            "error": "ESP32 IR receiver not connected",
            "note": "Connect ESP32-S3 with IR receiver (TSOP38238) and use esp32_companion module",
            "expected_protocol": "JSON-RPC over CDC/ACM: {\"method\": \"ir_learn\", \"params\": {\"timeout\": 10}}"
        }
    
    async def esp32_transmit(self, pattern: List[int], frequency: int = 38000, options: Dict = None) -> Dict[str, Any]:
        """Transmit IR via ESP32 (more powerful than phone blaster)."""
        options = options or {}
        
        # Placeholder for ESP32 companion protocol
        return {
            "error": "ESP32 IR transmitter not connected",
            "note": "Connect ESP32-S3 with IR LED and use esp32_companion module",
            "expected_protocol": "JSON-RPC over CDC/ACM: {\"method\": \"ir_transmit\", \"params\": {\"pattern\": [...], \"frequency\": 38000}}"
        }
    
    # ==================== Export/Import ====================
    
    async def export_all(self) -> Dict[str, Any]:
        """Export all codes, macros, favorites."""
        return {
            "builtin_codes": {k: asdict(v) for k, v in self.db.BUILTIN_CODES.items()},
            "custom_codes": {k: asdict(v) for k, v in self.custom_codes.items()},
            "macros": {k: asdict(v) for k, v in self.macros.items()},
            "favorites": {k: asdict(v) for k, v in self.favorites.items()},
            "exported_at": datetime.now().isoformat(),
            "version": "1.0"
        }
    
    async def import_data(self, data: Dict) -> Dict[str, Any]:
        """Import codes, macros, favorites."""
        imported = {"codes": 0, "macros": 0, "favorites": 0}
        
        for name, code_data in data.get("custom_codes", {}).items():
            self.custom_codes[name] = IRCode(**code_data)
            imported["codes"] += 1
        
        for name, macro_data in data.get("macros", {}).items():
            self.macros[name] = IRMacro(**macro_data)
            imported["macros"] += 1
        
        for name, fav_data in data.get("favorites", {}).items():
            self.favorites[name] = IRFavorite(**fav_data)
            imported["favorites"] += 1
        
        self._save_persistent_data()
        return {"success": True, "imported": imported}


async def main():
    ir = IRAdvanced()
    result = await ir.get_frequencies()
    print(json.dumps(result, indent=2))
    result = await ir.list_codes()
    print(json.dumps(result, indent=2)[:2000])


if __name__ == "__main__":
    asyncio.run(main())