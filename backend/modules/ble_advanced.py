#!/usr/bin/env python3
"""
Advanced BLE module for PhoneFlipper.
BLE scanner with RSSI graph, manufacturer data decoding, UUID/service/char explorer,
GATT read/write/notify, BLE advertiser, GATT peripheral mode, device history.
"""

import asyncio
import json
import shutil
import subprocess
import struct
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict, field
from datetime import datetime
from enum import Enum
import uuid as uuid_module


class BLEAddressType(Enum):
    PUBLIC = "public"
    RANDOM = "random"
    RPA = "rpa"  # Resolvable Private Address
    NRPA = "nrpa"  # Non-Resolvable Private Address


@dataclass
class BLEDevice:
    """Enhanced BLE device with full analysis."""
    address: str
    address_type: str = BLEAddressType.RANDOM.value
    name: Optional[str] = None
    rssi: Optional[int] = None
    tx_power: Optional[int] = None
    manufacturer_data: Dict[str, bytes] = field(default_factory=dict)
    service_uuids: List[str] = field(default_factory=list)
    service_data: Dict[str, bytes] = field(default_factory=dict)
    appearance: Optional[int] = None
    connectable: bool = True
    bonded: bool = False
    last_seen: str = field(default_factory=lambda: datetime.now().isoformat())
    rssi_history: List[Dict] = field(default_factory=list)  # [{"rssi": -50, "timestamp": "..."}]
    decoded_manufacturer: Optional[Dict] = None
    decoded_services: List[Dict] = field(default_factory=list)


@dataclass
class BLEService:
    """GATT Service."""
    uuid: str
    handle: int
    end_handle: int
    primary: bool = True
    characteristics: List['BLECharacteristic'] = field(default_factory=list)


@dataclass
class BLECharacteristic:
    """GATT Characteristic."""
    uuid: str
    handle: int
    value_handle: int
    properties: List[str]  # read, write, notify, indicate, etc.
    value: Optional[bytes] = None
    descriptors: List['BLEDescriptor'] = field(default_factory=list)


@dataclass
class BLEDescriptor:
    """GATT Descriptor."""
    uuid: str
    handle: int
    value: Optional[bytes] = None


# Known Manufacturer IDs (Bluetooth SIG assigned)
MANUFACTURERS = {
    0x004C: "Apple",
    0x0006: "Microsoft",
    0x00E0: "Google",
    0x0075: "Samsung",
    0x01D7: "Xiaomi",
    0x02E5: "Tile",
    0x004C: "Apple",
    0x00D4: "Nordic Semiconductor",
    0x02E5: "Tile",
    0x03D3: "Espressif (ESP32)",
    0x02E5: "Tile",
    0x004C: "Apple",
    0x000F: "Broadcom",
    0x0075: "Samsung Electronics",
    0x01D7: "Xiaomi",
    0x02E5: "Tile",
    0x03D3: "Espressif Systems",
    0x004C: "Apple Inc.",
    0x00E0: "Google",
    0x0006: "Microsoft",
    0x0075: "Samsung",
    0x01D7: "Xiaomi",
    0x02E5: "Tile",
    0x03D3: "Espressif",
}

# Known Service UUIDs (16-bit)
STANDARD_SERVICES = {
    0x1800: "Generic Access",
    0x1801: "Generic Attribute",
    0x1802: "Immediate Alert",
    0x1803: "Link Loss",
    0x1804: "Tx Power",
    0x1805: "Current Time Service",
    0x1806: "Reference Time Update Service",
    0x1807: "Next DST Change Service",
    0x1808: "Glucose",
    0x1809: "Health Thermometer",
    0x180A: "Device Information",
    0x180D: "Heart Rate",
    0x180E: "Phone Alert Status",
    0x180F: "Battery Service",
    0x1810: "Blood Pressure",
    0x1811: "Alert Notification",
    0x1812: "Human Interface Device",
    0x1813: "Scan Parameters",
    0x1814: "Running Speed and Cadence",
    0x1815: "Automation IO",
    0x1816: "Cycling Speed and Cadence",
    0x1818: "Cycling Power",
    0x1819: "Location and Navigation",
    0x181A: "Environmental Sensing",
    0x181B: "Body Composition",
    0x181C: "User Data",
    0x181D: "Weight Scale",
    0x181E: "Bond Management",
    0x181F: "Continuous Glucose Monitoring",
    0x1820: "Internet Protocol Support",
    0x1821: "Indoor Positioning",
    0x1822: "Pulse Oximeter",
    0x1823: "HTTP Proxy",
    0x1824: "Transport Discovery",
    0x1825: "Object Transfer",
    0x1826: "Fitness Machine",
    0x1827: "Mesh Provisioning",
    0x1828: "Mesh Proxy",
    0x183A: "Audio Input Control",
    0x183B: "Volume Control",
    0x183C: "Volume Offset Control",
    0x1840: "Coordinated Set Identification",
    0x1841: "Device Time",
    0x1842: "Media Control",
    0x1843: "Generic Media Transport",
    0x1844: "Telephone Bearer",
    0x1845: "Generic Telephone Bearer",
    0x1847: "Public Key Credential",
    0x1848: "Hearing Access",
    0x1849: "Broadcast Audio Scan",
    0x184A: "Published Audio Capabilities",
    0x184B: "Basic Audio Announcement",
    0x184C: "Broadcast Audio Announcement",
    0x184D: "Common Audio",
    0x184E: "Microphone Control",
    0x184F: "Media Transport Control",
    0x1850: "Gaming Audio",
    0x1851: "Arc",
    0xFEAA: "Eddystone",
    0xFE95: "iBeacon",
}

# Known Characteristic UUIDs (16-bit)
STANDARD_CHARACTERISTICS = {
    0x2A00: "Device Name",
    0x2A01: "Appearance",
    0x2A02: "Peripheral Privacy Flag",
    0x2A03: "Reconnection Address",
    0x2A04: "Peripheral Preferred Connection Parameters",
    0x2A05: "Service Changed",
    0x2A19: "Battery Level",
    0x2A24: "Model Number String",
    0x2A25: "Serial Number String",
    0x2A26: "Firmware Revision String",
    0x2A27: "Hardware Revision String",
    0x2A28: "Software Revision String",
    0x2A29: "Manufacturer Name String",
    0x2A2B: "IEEE 11073-20601 Regulatory Certification Data List",
    0x2A37: "Heart Rate Measurement",
    0x2A38: "Body Sensor Location",
    0x2A58: "Device Information",
}


class BLEAdvanced:
    """Advanced BLE scanner and GATT explorer."""
    
    def __init__(self):
        self.has_bluetoothctl = shutil.which("bluetoothctl") is not None
        self.has_btmgmt = shutil.which("btmgmt") is not None
        self.has_hcitool = shutil.which("hcitool") is not None
        self.devices: Dict[str, BLEDevice] = {}
        self.device_history: List[BLEDevice] = []
        self.gatt_cache: Dict[str, List[BLEService]] = {}
    
    # ==================== Scanning ====================
    
    async def scan(self, options: Dict = None) -> Dict[str, Any]:
        """Scan for BLE devices with full analysis."""
        options = options or {}
        duration = options.get("duration", 10)
        passive = options.get("passive", False)
        
        devices = []
        
        if self.has_bluetoothctl:
            devices = await self._scan_bluetoothctl(duration, passive)
        
        # Update device cache and history
        for device in devices:
            self._update_device_cache(device)
            self.device_history.append(device)
            if len(self.device_history) > 200:
                self.device_history = self.device_history[-200:]
        
        return {
            "devices": [asdict(d) for d in devices],
            "scanner": "bluetoothctl" if self.has_bluetoothctl else "none",
            "count": len(devices),
            "timestamp": datetime.now().isoformat(),
            "history_count": len(self.device_history)
        }
    
    async def _scan_bluetoothctl(self, duration: int, passive: bool) -> List[BLEDevice]:
        """Scan using bluetoothctl."""
        devices = []
        try:
            # Start scan
            cmd = ["bluetoothctl", "--timeout", str(duration), "scan", "on"]
            if passive:
                cmd.append("passive")
            
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await asyncio.sleep(duration + 2)
            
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
                            address = parts[1]
                            name = parts[2]
                            
                            # Get detailed info
                            info = await self._get_device_info_bluetoothctl(address)
                            device = BLEDevice(
                                address=address,
                                name=name,
                                **info
                            )
                            devices.append(device)
            
            # Stop scan
            await asyncio.create_subprocess_exec(
                "bluetoothctl", "scan", "off",
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL
            )
        except Exception as e:
            pass
        
        return devices
    
    async def _get_device_info_bluetoothctl(self, address: str) -> Dict:
        """Get detailed device info from bluetoothctl."""
        info = {}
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
                        info[key.strip().lower().replace(" ", "_")] = val.strip()
        except:
            pass
        return info
    
    def _update_device_cache(self, device: BLEDevice):
        """Update device cache with RSSI history."""
        if device.address in self.devices:
            existing = self.devices[device.address]
            # Merge data
            if device.rssi is not None:
                existing.rssi = device.rssi
                existing.rssi_history.append({
                    "rssi": device.rssi,
                    "timestamp": device.last_seen
                })
                # Keep last 100 RSSI readings
                if len(existing.rssi_history) > 100:
                    existing.rssi_history = existing.rssi_history[-100:]
            if device.name:
                existing.name = device.name
            if device.manufacturer_data:
                existing.manufacturer_data = device.manufacturer_data
                existing.decoded_manufacturer = self._decode_manufacturer_data(device.manufacturer_data)
            if device.service_uuids:
                existing.service_uuids = device.service_uuids
                existing.decoded_services = self._decode_service_uuids(device.service_uuids)
            existing.last_seen = device.last_seen
        else:
            device.decoded_manufacturer = self._decode_manufacturer_data(device.manufacturer_data)
            device.decoded_services = self._decode_service_uuids(device.service_uuids)
            if device.rssi is not None:
                device.rssi_history.append({
                    "rssi": device.rssi,
                    "timestamp": device.last_seen
                })
            self.devices[device.address] = device
    
    def _decode_manufacturer_data(self, mfg_data: Dict[str, bytes]) -> Optional[Dict]:
        """Decode manufacturer-specific data."""
        results = {}
        for company_id_str, data in mfg_data.items():
            try:
                company_id = int(company_id_str, 16) if isinstance(company_id_str, str) else company_id_str
                name = MANUFACTURERS.get(company_id, f"Unknown (0x{company_id:04X})")
                
                decoded = {
                    "company_id": f"0x{company_id:04X}",
                    "company_name": name,
                    "raw_data": data.hex() if isinstance(data, bytes) else str(data),
                    "length": len(data) if isinstance(data, bytes) else 0
                }
                
                # Try to decode known formats
                if company_id == 0x004C:  # Apple
                    decoded["apple"] = self._decode_apple_mfg(data)
                elif company_id == 0x00E0:  # Google
                    decoded["google"] = self._decode_google_mfg(data)
                elif company_id == 0x02E5:  # Tile
                    decoded["tile"] = self._decode_tile_mfg(data)
                
                results[company_id_str] = decoded
            except:
                pass
        return results if results else None
    
    def _decode_apple_mfg(self, data: bytes) -> Dict:
        """Decode Apple manufacturer data (iBeacon, AirDrop, etc.)."""
        if len(data) < 2:
            return {"type": "unknown"}
        
        msg_type = data[0]
        length = data[1]
        
        result = {"type": msg_type, "length": length}
        
        if msg_type == 0x02 and len(data) >= 22:  # iBeacon
            uuid_bytes = data[2:18]
            major = struct.unpack(">H", data[18:20])[0]
            minor = struct.unpack(">H", data[20:22])[0]
            tx_power = struct.unpack("b", data[22:23])[0] if len(data) > 22 else 0
            result["ibeacon"] = {
                "uuid": str(uuid_module.UUID(bytes=uuid_bytes)),
                "major": major,
                "minor": minor,
                "tx_power": tx_power
            }
        elif msg_type == 0x05:  # AirDrop
            result["airdrop"] = {"data": data[2:].hex()}
        elif msg_type == 0x10:  # Nearby
            result["nearby"] = {"data": data[2:].hex()}
        
        return result
    
    def _decode_google_mfg(self, data: bytes) -> Dict:
        """Decode Google manufacturer data (Eddystone, Fast Pair)."""
        if len(data) < 1:
            return {"type": "unknown"}
        
        frame_type = data[0]
        result = {"frame_type": frame_type}
        
        if frame_type == 0x00:  # Eddystone-UID
            result["eddystone_uid"] = {
                "namespace": data[1:11].hex(),
                "instance": data[11:17].hex(),
                "tx_power": struct.unpack("b", data[17:18])[0] if len(data) > 17 else 0
            }
        elif frame_type == 0x10:  # Eddystone-URL
            result["eddystone_url"] = self._decode_eddystone_url(data[1:])
        elif frame_type == 0x20:  # Eddystone-TLM
            result["eddystone_tlm"] = {
                "version": data[1],
                "battery_mv": struct.unpack(">H", data[2:4])[0],
                "temp_c": struct.unpack(">h", data[4:6])[0] / 256,
                "adv_count": struct.unpack(">I", data[6:10])[0],
                "sec_count": struct.unpack(">I", data[10:14])[0]
            }
        
        return result
    
    def _decode_eddystone_url(self, data: bytes) -> Dict:
        """Decode Eddystone URL."""
        if len(data) < 1:
            return {"url": ""}
        
        scheme_prefixes = [
            "http://www.", "https://www.", "http://", "https://"
        ]
        scheme = scheme_prefixes[data[0]] if data[0] < len(scheme_prefixes) else ""
        
        encodings = [
            ".com/", ".org/", ".edu/", ".net/", ".info/", ".biz/", ".gov/",
            ".com", ".org", ".edu", ".net", ".info", ".biz", ".gov"
        ]
        
        url = scheme
        for byte in data[1:]:
            if byte < len(encodings):
                url += encodings[byte]
            else:
                url += chr(byte)
        
        return {"url": url}
    
    def _decode_tile_mfg(self, data: bytes) -> Dict:
        """Decode Tile manufacturer data."""
        return {"raw": data.hex()}
    
    def _decode_service_uuids(self, uuids: List[str]) -> List[Dict]:
        """Decode service UUIDs to human-readable names."""
        results = []
        for uuid_str in uuids:
            decoded = {"uuid": uuid_str}
            
            # Check 16-bit UUIDs
            if uuid_str.startswith("0000") and uuid_str.endswith("0000-1000-8000-00805f9b34fb"):
                try:
                    uuid_16 = int(uuid_str[4:8], 16)
                    if uuid_16 in STANDARD_SERVICES:
                        decoded["name"] = STANDARD_SERVICES[uuid_16]
                        decoded["standard"] = True
                except:
                    pass
            
            # Check known 128-bit UUIDs
            known_128bit = {
                "0000feaa-0000-1000-8000-00805f9b34fb": "Eddystone",
                "0000fe95-0000-1000-8000-00805f9b34fb": "iBeacon",
                "6e400001-b5a3-f393-e0a9-e50e24dcca9e": "Nordic UART Service",
                "0000180d-0000-1000-8000-00805f9b34fb": "Heart Rate",
                "0000180f-0000-1000-8000-00805f9b34fb": "Battery Service",
                "00001812-0000-1000-8000-00805f9b34fb": "Human Interface Device",
            }
            if uuid_str.lower() in known_128bit:
                decoded["name"] = known_128bit[uuid_str.lower()]
                decoded["standard"] = True
            
            results.append(decoded)
        
        return results
    
    # ==================== GATT Operations ====================
    
    async def gatt_connect(self, address: str, options: Dict = None) -> Dict[str, Any]:
        """Connect to BLE device and discover services."""
        options = options or {}
        
        if not self.has_bluetoothctl:
            return {"error": "bluetoothctl not available"}
        
        try:
            # Connect
            proc = await asyncio.create_subprocess_exec(
                "bluetoothctl", "connect", address,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=10)
            
            if proc.returncode != 0:
                return {"error": f"Connection failed: {stderr.decode()}", "success": False}
            
            # Discover services
            services = await self._gatt_discover_services(address)
            
            # Cache
            self.gatt_cache[address] = services
            
            return {
                "success": True,
                "address": address,
                "services": [asdict(s) for s in services],
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            return {"error": str(e), "success": False}
    
    async def _gatt_discover_services(self, address: str) -> List[BLEService]:
        """Discover GATT services using bluetoothctl."""
        services = []
        try:
            # Use gatttool or bluetoothctl menu gatt
            proc = await asyncio.create_subprocess_exec(
                "bluetoothctl", "menu", "gatt",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            # This is complex with bluetoothctl - in practice would use gatttool or dbus
            # Placeholder for now
            pass
        except:
            pass
        return services
    
    async def gatt_read(self, address: str, handle: int, options: Dict = None) -> Dict[str, Any]:
        """Read GATT characteristic value."""
        if not self.has_bluetoothctl:
            return {"error": "bluetoothctl not available"}
        
        try:
            proc = await asyncio.create_subprocess_exec(
                "bluetoothctl", "menu", "gatt", "select-attribute", str(handle), "read",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=5)
            
            return {
                "handle": handle,
                "value": stdout.decode().strip(),
                "success": proc.returncode == 0,
                "error": stderr.decode() if proc.returncode != 0 else None
            }
        except Exception as e:
            return {"error": str(e)}
    
    async def gatt_write(self, address: str, handle: int, value: bytes, options: Dict = None) -> Dict[str, Any]:
        """Write GATT characteristic value."""
        if not self.has_bluetoothctl:
            return {"error": "bluetoothctl not available"}
        
        try:
            value_hex = " ".join(f"{b:02x}" for b in value)
            proc = await asyncio.create_subprocess_exec(
                "bluetoothctl", "menu", "gatt", "select-attribute", str(handle), "write", value_hex,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=5)
            
            return {
                "handle": handle,
                "success": proc.returncode == 0,
                "error": stderr.decode() if proc.returncode != 0 else None
            }
        except Exception as e:
            return {"error": str(e)}
    
    async def gatt_notify(self, address: str, handle: int, enable: bool, options: Dict = None) -> Dict[str, Any]:
        """Enable/disable GATT notifications."""
        if not self.has_bluetoothctl:
            return {"error": "bluetoothctl not available"}
        
        try:
            cmd = "notify" if enable else "unnotify"
            proc = await asyncio.create_subprocess_exec(
                "bluetoothctl", "menu", "gatt", "select-attribute", str(handle), cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=5)
            
            return {
                "handle": handle,
                "notify": enable,
                "success": proc.returncode == 0,
                "error": stderr.decode() if proc.returncode != 0 else None
            }
        except Exception as e:
            return {"error": str(e)}
    
    # ==================== BLE Advertiser ====================
    
    async def advertise(self, options: Dict = None) -> Dict[str, Any]:
        """Start BLE advertising (peripheral mode)."""
        options = options or {}
        
        if not self.has_bluetoothctl:
            return {"error": "bluetoothctl not available"}
        
        # This requires BlueZ 5.48+ and appropriate permissions
        # Using btmgmt for more control
        if self.has_btmgmt:
            return await self._advertise_btmgmt(options)
        
        return {"error": "BLE advertising requires btmgmt and BlueZ 5.48+"}
    
    async def _advertise_btmgmt(self, options: Dict) -> Dict[str, Any]:
        """Advertise using btmgmt."""
        # Complex - requires root and specific BlueZ configuration
        # Placeholder
        return {
            "error": "BLE advertising not fully implemented",
            "note": "Requires root, btmgmt, and BlueZ peripheral mode setup"
        }
    
    async def stop_advertising(self) -> Dict[str, Any]:
        """Stop BLE advertising."""
        if self.has_btmgmt:
            try:
                proc = await asyncio.create_subprocess_exec(
                    "btmgmt", "power", "off",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                await proc.communicate()
                return {"success": True}
            except:
                pass
        return {"error": "Not advertising or btmgmt not available"}
    
    # ==================== Device Management ====================
    
    async def get_device(self, address: str) -> Optional[BLEDevice]:
        """Get cached device."""
        return self.devices.get(address)
    
    async def get_device_history(self, address: str, limit: int = 50) -> List[Dict]:
        """Get RSSI history for a device."""
        device = self.devices.get(address)
        if device:
            return device.rssi_history[-limit:]
        return []
    
    async def list_cached_devices(self) -> Dict[str, Any]:
        """List all cached devices."""
        return {
            "devices": [asdict(d) for d in self.devices.values()],
            "count": len(self.devices)
        }
    
    async def clear_cache(self) -> Dict[str, Any]:
        """Clear device cache and history."""
        self.devices.clear()
        self.device_history.clear()
        self.gatt_cache.clear()
        return {"success": True}
    
    # ==================== Pairing ====================
    
    async def pair(self, address: str, options: Dict = None) -> Dict[str, Any]:
        """Pair with BLE device."""
        options = options or {}
        
        if not self.has_bluetoothctl:
            return {"error": "bluetoothctl not available"}
        
        try:
            proc = await asyncio.create_subprocess_exec(
                "bluetoothctl", "pair", address,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30)
            
            return {
                "address": address,
                "success": proc.returncode == 0,
                "output": stdout.decode(),
                "error": stderr.decode() if proc.returncode != 0 else None
            }
        except Exception as e:
            return {"error": str(e)}
    
    async def unpair(self, address: str) -> Dict[str, Any]:
        """Unpair/remove BLE device."""
        if not self.has_bluetoothctl:
            return {"error": "bluetoothctl not available"}
        
        try:
            proc = await asyncio.create_subprocess_exec(
                "bluetoothctl", "remove", address,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=10)
            
            # Also remove from cache
            if address in self.devices:
                del self.devices[address]
            
            return {
                "address": address,
                "success": proc.returncode == 0,
                "output": stdout.decode(),
                "error": stderr.decode() if proc.returncode != 0 else None
            }
        except Exception as e:
            return {"error": str(e)}
    
    # ==================== Export/Analysis ====================
    
    def get_rssi_series(self, address: str) -> List[Dict]:
        """Get RSSI time series for graphing."""
        device = self.devices.get(address)
        if not device:
            return []
        return device.rssi_history
    
    async def export_devices(self) -> Dict[str, Any]:
        """Export all device data."""
        return {
            "cached_devices": [asdict(d) for d in self.devices.values()],
            "history": [asdict(d) for d in self.device_history],
            "exported_at": datetime.now().isoformat()
        }


async def main():
    ble = BLEAdvanced()
    result = await ble.scan({"duration": 5})
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())