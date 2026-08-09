#!/usr/bin/env python3
"""
Advanced NFC module for PhoneFlipper.
NDEF tools, ISO-DEP/APDU console, tag history, saved tags, protocol detection, hex viewer, HCE emulation.
"""

import asyncio
import json
import shutil
import subprocess
import base64
import binascii
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict, field
from datetime import datetime
from enum import Enum


class NFCTagType(Enum):
    """NFC tag type classification."""
    UNKNOWN = "unknown"
    TYPE_1 = "type1"  # Topaz/Jewel
    TYPE_2 = "type2"  # Mifare Ultralight, NTAG2xx
    TYPE_3 = "type3"  # FeliCa
    TYPE_4_A = "type4a"  # ISO-DEP A (Mifare DESFire, etc.)
    TYPE_4_B = "type4b"  # ISO-DEP B
    TYPE_5 = "type5"  # ISO 15693 (ICODE, etc.)
    MIFARE_CLASSIC = "mifare_classic"
    MIFARE_DESFIRE = "mifare_desfire"
    ISO_DEP = "iso_dep"
    FELICA = "felica"


class NDEFRecordType(Enum):
    """NDEF record type names."""
    TEXT = "text"
    URI = "uri"
    SMART_POSTER = "smart_poster"
    HANDOVER = "handover"
    BLUETOOTH = "bluetooth"
    WIFI = "wifi"
    VCARD = "vcard"
    MIME = "mime"
    EXTERNAL = "external"
    UNKNOWN = "unknown"


@dataclass
class NDEFRecord:
    """Parsed NDEF record."""
    tnf: int  # Type Name Format
    type: str
    payload: bytes
    identifier: bytes = field(default_factory=bytes)
    parsed: Optional[Dict[str, Any]] = None


@dataclass
class NFCTag:
    """Enhanced NFC tag with full analysis."""
    id: str
    type: str
    tech: List[str]
    payload: Optional[str] = None
    ndef_records: List[Dict] = field(default_factory=list)
    atqa: Optional[str] = None
    sak: Optional[str] = None
    ats: Optional[str] = None
    historical_bytes: Optional[str] = None
    protocol_info: Optional[Dict] = None
    tag_type: str = NFCTagType.UNKNOWN.value
    mifare_classic_uid: Optional[str] = None
    mifare_classic_type: Optional[str] = None
    last_seen: str = field(default_factory=lambda: datetime.now().isoformat())
    raw_dump: Optional[Dict] = None  # Full raw data for hex viewer


class NFCAdvanced:
    """Advanced NFC tag scanning and analysis."""
    
    def __init__(self):
        self.has_termux_nfc = shutil.which("termux-nfc") is not None
        self.has_nfc_tools = self._check_nfc_tools()
        self.tag_history: List[NFCTag] = []
        self.saved_tags: Dict[str, NFCTag] = {}
    
    def _check_nfc_tools(self) -> Dict[str, bool]:
        """Check for additional NFC tools."""
        tools = {}
        for tool in ["nfc-list", "nfc-poll", "mfcuk", "mfoc", "nfc-mfclassic", "nfc-mfultralight", "nfc-emulate"]:
            tools[tool] = shutil.which(tool) is not None
        return tools
    
    async def scan(self, options: Dict = None) -> Dict[str, Any]:
        """Scan for NFC tags with full analysis."""
        options = options or {}
        timeout = options.get("timeout", 10)
        
        tags = []
        
        if self.has_termux_nfc:
            tags = await self._scan_termux_nfc(timeout)
        
        # Try libnfc tools if available
        if not tags and self.has_nfc_tools.get("nfc-poll"):
            tags = await self._scan_libnfc(timeout)
        
        # Add to history
        for tag in tags:
            self.tag_history.append(tag)
            if len(self.tag_history) > 100:
                self.tag_history = self.tag_history[-100:]
        
        return {
            "tags": [asdict(t) for t in tags],
            "scanner": "termux_api" if self.has_termux_nfc else "libnfc" if tags else "none",
            "count": len(tags),
            "timestamp": datetime.now().isoformat(),
            "history_count": len(self.tag_history)
        }
    
    async def _scan_termux_nfc(self, timeout: int) -> List[NFCTag]:
        """Scan using termux-nfc."""
        tags = []
        try:
            proc = await asyncio.create_subprocess_exec(
                "termux-nfc", "-t", str(timeout),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout + 5)
            
            if proc.returncode == 0 and stdout.decode().strip():
                data = json.loads(stdout.decode())
                tag = self._parse_termux_tag(data)
                tags.append(tag)
        except Exception as e:
            pass
        return tags
    
    async def _scan_libnfc(self, timeout: int) -> List[NFCTag]:
        """Scan using nfc-poll from libnfc."""
        tags = []
        try:
            proc = await asyncio.create_subprocess_exec(
                "nfc-poll", "-t", str(timeout),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout + 5)
            
            if proc.returncode == 0:
                tag = self._parse_libnfc_output(stdout.decode())
                if tag:
                    tags.append(tag)
        except:
            pass
        return tags
    
    def _parse_termux_tag(self, data: Dict) -> NFCTag:
        """Parse termux-nfc output into enhanced tag."""
        tag_id = data.get("id", "").replace(" ", "").upper()
        tech = data.get("tech", [])
        payload = data.get("payload")
        ndef_records = data.get("ndef_records", [])
        
        # Determine tag type from tech list
        tag_type = self._detect_tag_type(tech, data)
        
        # Parse NDEF records
        parsed_records = [self._parse_ndef_record(r) for r in ndef_records]
        
        return NFCTag(
            id=tag_id,
            type=data.get("type", "Unknown"),
            tech=tech,
            payload=payload,
            ndef_records=[asdict(r) for r in parsed_records],
            tag_type=tag_type.value,
            raw_dump=data
        )
    
    def _parse_libnfc_output(self, output: str) -> Optional[NFCTag]:
        """Parse nfc-poll output."""
        # Simplified parsing - real implementation would be more complete
        lines = output.strip().split('\n')
        tag_data = {}
        for line in lines:
            if ':' in line:
                key, val = line.split(':', 1)
                tag_data[key.strip().lower()] = val.strip()
        
        if not tag_data:
            return None
        
        return NFCTag(
            id=tag_data.get("uid", ""),
            type=tag_data.get("type", "Unknown"),
            tech=[tag_data.get("modulation", "")],
            tag_type=NFCTagType.UNKNOWN.value,
            raw_dump=tag_data
        )
    
    def _detect_tag_type(self, tech: List[str], data: Dict) -> NFCTagType:
        """Detect tag type from tech list and data."""
        tech_str = " ".join(tech).lower()
        
        if "mifareclassic" in tech_str or "mifare classic" in tech_str:
            return NFCTagType.MIFARE_CLASSIC
        elif "mifareultralight" in tech_str or "mifare ultralight" in tech_str or "ntag" in tech_str:
            return NFCTagType.TYPE_2
        elif "mifaredesfire" in tech_str or "mifare desfire" in tech_str:
            return NFCTagType.MIFARE_DESFIRE
        elif "iso-dep" in tech_str or "isodep" in tech_str:
            return NFCTagType.ISO_DEP
        elif "felica" in tech_str:
            return NFCTagType.FELICA
        elif "nfc-a" in tech_str or "nfca" in tech_str:
            # Check SAK for more precise detection
            sak = data.get("sak", "")
            if sak == "0x20" or sak == "20":
                return NFCTagType.MIFARE_CLASSIC
            elif sak == "0x08" or sak == "8":
                return NFCTagType.TYPE_2
            elif sak == "0x28" or sak == "40":
                return NFCTagType.ISO_DEP
            return NFCTagType.TYPE_2
        elif "nfc-b" in tech_str or "nfcb" in tech_str:
            return NFCTagType.TYPE_4_B
        elif "nfc-f" in tech_str or "nfcv" in tech_str:
            return NFCTagType.TYPE_5
        
        return NFCTagType.UNKNOWN
    
    def _parse_ndef_record(self, record: Dict) -> NDEFRecord:
        """Parse a single NDEF record."""
        tnf = record.get("tnf", 0)
        type_bytes = record.get("type", [])
        payload_bytes = record.get("payload", [])
        id_bytes = record.get("id", [])
        
        # Convert from termux-nfc format (list of ints)
        type_str = "".join(chr(b) for b in type_bytes) if isinstance(type_bytes, list) else str(type_bytes)
        payload = bytes(payload_bytes) if isinstance(payload_bytes, list) else bytes(payload_bytes, 'utf-8') if isinstance(payload_bytes, str) else bytes(payload_bytes)
        identifier = bytes(id_bytes) if isinstance(id_bytes, list) else bytes(id_bytes)
        
        parsed = self._decode_ndef_payload(tnf, type_str, payload)
        
        return NDEFRecord(
            tnf=tnf,
            type=type_str,
            payload=payload,
            identifier=identifier,
            parsed=parsed
        )
    
    def _decode_ndef_payload(self, tnf: int, type_str: str, payload: bytes) -> Optional[Dict]:
        """Decode NDEF payload based on TNF and type."""
        try:
            if tnf == 0x01:  # Well-known type
                if type_str == "T":  # Text
                    return self._decode_text_record(payload)
                elif type_str == "U":  # URI
                    return self._decode_uri_record(payload)
                elif type_str == "Sp":  # Smart Poster
                    return self._decode_smart_poster(payload)
                elif type_str == "Hs":  # Handover Select
                    return {"type": "handover_select", "data": payload.hex()}
                elif type_str == "Hr":  # Handover Request
                    return {"type": "handover_request", "data": payload.hex()}
                elif type_str == "bt":  # Bluetooth
                    return {"type": "bluetooth", "data": payload.hex()}
                elif type_str == "wf":  # WiFi
                    return {"type": "wifi", "data": payload.hex()}
            elif tnf == 0x02:  # MIME type
                return {"type": "mime", "mime_type": type_str, "data": payload.hex()}
            elif tnf == 0x04:  # External type
                return {"type": "external", "domain": type_str, "data": payload.hex()}
        except:
            pass
        return {"raw": payload.hex(), "type_str": type_str, "tnf": tnf}
    
    def _decode_text_record(self, payload: bytes) -> Dict:
        """Decode NDEF Text record."""
        if not payload:
            return {"type": "text", "text": "", "lang": ""}
        status = payload[0]
        lang_len = status & 0x3F
        lang = payload[1:1+lang_len].decode('ascii', errors='ignore')
        text = payload[1+lang_len:].decode('utf-8', errors='ignore')
        return {"type": "text", "text": text, "lang": lang, "encoding": "utf-8" if (status & 0x80) else "utf-16"}
    
    def _decode_uri_record(self, payload: bytes) -> Dict:
        """Decode NDEF URI record."""
        if not payload:
            return {"type": "uri", "uri": ""}
        prefix_code = payload[0]
        prefixes = [
            "", "http://www.", "https://www.", "http://", "https://",
            "tel:", "mailto:", "ftp://anonymous:", "ftp://ftp.", "ftps://",
            "sftp://", "smb://", "nfs://", "ftp://", "dav://", "news:",
            "telnet://", "imap:", "rtsp://", "urn:", "pop:", "sip:",
            "sips:", "tftp:", "btspp:", "btl2cap:", "btgoep:", "tcpobex:",
            "irdaobex:", "file://", "urn:epc:id:", "urn:epc:tag:", "urn:epc:pat:",
            "urn:epc:raw:", "urn:epc:", "urn:nfc:"
        ]
        prefix = prefixes[prefix_code] if prefix_code < len(prefixes) else ""
        uri = prefix + payload[1:].decode('utf-8', errors='ignore')
        return {"type": "uri", "uri": uri}
    
    def _decode_smart_poster(self, payload: bytes) -> Dict:
        """Decode Smart Poster (contains nested NDEF records)."""
        # Simplified - real implementation would parse nested records
        return {"type": "smart_poster", "data": payload.hex()}
    
    async def tag_info(self, tag_id: str, options: Dict = None) -> Dict[str, Any]:
        """Get detailed info for a specific tag from history/saved."""
        options = options or {}
        
        # Check history
        for tag in self.tag_history:
            if tag.id == tag_id:
                return {"tag": asdict(tag), "source": "history"}
        
        # Check saved tags
        if tag_id in self.saved_tags:
            return {"tag": asdict(self.saved_tags[tag_id]), "source": "saved"}
        
        return {"error": f"Tag {tag_id} not found in history or saved tags"}
    
    async def save_tag(self, tag_data: Dict) -> Dict[str, Any]:
        """Save a tag to persistent storage."""
        tag = NFCTag(**tag_data)
        self.saved_tags[tag.id] = tag
        return {"success": True, "tag_id": tag.id, "message": "Tag saved"}
    
    async def delete_saved_tag(self, tag_id: str) -> Dict[str, Any]:
        """Delete a saved tag."""
        if tag_id in self.saved_tags:
            del self.saved_tags[tag_id]
            return {"success": True, "tag_id": tag_id}
        return {"error": f"Tag {tag_id} not found in saved tags"}
    
    async def list_saved_tags(self) -> Dict[str, Any]:
        """List all saved tags."""
        return {
            "tags": [asdict(t) for t in self.saved_tags.values()],
            "count": len(self.saved_tags)
        }
    
    async def get_history(self, limit: int = 50) -> Dict[str, Any]:
        """Get tag scan history."""
        return {
            "tags": [asdict(t) for t in self.tag_history[-limit:]],
            "count": len(self.tag_history)
        }
    
    async def clear_history(self) -> Dict[str, Any]:
        """Clear tag history."""
        self.tag_history.clear()
        return {"success": True}
    
    # ==================== ISO-DEP / APDU ====================
    
    async def iso_dep_transceive(self, tag_id: str, apdu: str, options: Dict = None) -> Dict[str, Any]:
        """Send APDU command to ISO-DEP tag (via Termux:API or libnfc)."""
        options = options or {}
        
        if not self.has_termux_nfc:
            return {"error": "termux-nfc not available for ISO-DEP"}
        
        try:
            # termux-nfc doesn't directly support APDU - would need libnfc
            # This is a placeholder for when libnfc tools are available
            return {
                "error": "ISO-DEP APDU requires libnfc tools (nfc-mfclassic, nfc-emulate, etc.)",
                "available_tools": self.has_nfc_tools
            }
        except Exception as e:
            return {"error": str(e)}
    
    async def mifare_classic_auth(self, tag_id: str, block: int, key_type: str, key: str) -> Dict[str, Any]:
        """Authenticate Mifare Classic sector."""
        if not self.has_nfc_tools.get("nfc-mfclassic"):
            return {"error": "nfc-mfclassic tool not available"}
        
        try:
            proc = await asyncio.create_subprocess_exec(
                "nfc-mfclassic", "r", "a", str(block), key,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=10)
            
            return {
                "success": proc.returncode == 0,
                "block": block,
                "key_type": key_type,
                "data": stdout.decode() if proc.returncode == 0 else None,
                "error": stderr.decode() if proc.returncode != 0 else None
            }
        except Exception as e:
            return {"error": str(e)}
    
    # ==================== HCE Emulation ====================
    
    async def hce_emulate(self, tag_type: str, tag_data: Dict, options: Dict = None) -> Dict[str, Any]:
        """Start HCE card emulation (Android 4.4+)."""
        options = options or {}
        
        # This requires Android HCE APIs - not directly accessible from Termux
        # Would need a companion app or root access
        return {
            "error": "HCE emulation requires companion Android app or root access",
            "supported_types": ["ndef", "iso_dep", "felica"],
            "note": "Use ESP32-S3 with PN532 for card emulation instead"
        }
    
    # ==================== Hex Viewer Utilities ====================
    
    def hex_dump(self, data: bytes, offset: int = 0, length: int = 16) -> List[Dict]:
        """Generate hex dump lines."""
        lines = []
        for i in range(0, len(data), length):
            chunk = data[i:i+length]
            hex_str = " ".join(f"{b:02x}" for b in chunk)
            ascii_str = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
            lines.append({
                "offset": offset + i,
                "hex": hex_str,
                "ascii": ascii_str,
                "bytes": list(chunk)
            })
        return lines
    
    def compare_hex(self, data1: bytes, data2: bytes) -> List[Dict]:
        """Compare two byte arrays and return differences."""
        max_len = max(len(data1), len(data2))
        diffs = []
        for i in range(max_len):
            b1 = data1[i] if i < len(data1) else None
            b2 = data2[i] if i < len(data2) else None
            if b1 != b2:
                diffs.append({
                    "offset": i,
                    "byte1": f"{b1:02x}" if b1 is not None else "—",
                    "byte2": f"{b2:02x}" if b2 is not None else "—",
                    "ascii1": chr(b1) if b1 is not None and 32 <= b1 < 127 else "·",
                    "ascii2": chr(b2) if b2 is not None and 32 <= b2 < 127 else "·"
                })
        return diffs
    
    def calculate_crc(self, data: bytes, algorithm: str = "crc16") -> str:
        """Calculate CRC/checksum."""
        if algorithm == "crc16":
            crc = 0xFFFF
            for byte in data:
                crc ^= byte << 8
                for _ in range(8):
                    if crc & 0x8000:
                        crc = (crc << 1) ^ 0x1021
                    else:
                        crc <<= 1
                    crc &= 0xFFFF
            return f"{crc:04X}"
        elif algorithm == "crc32":
            import zlib
            return f"{zlib.crc32(data) & 0xFFFFFFFF:08X}"
        elif algorithm == "xor":
            result = 0
            for byte in data:
                result ^= byte
            return f"{result:02X}"
        return ""


async def main():
    nfc = NFCAdvanced()
    result = await nfc.scan({"timeout": 5})
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())