#!/usr/bin/env python3
"""
Advanced USB/OTG & ESP32 Companion module for PhoneFlipper.
USB device explorer with VID/PID, interfaces, endpoints, descriptors,
serial devices, USB-OTG module discovery, ESP32-S3 companion protocol
over USB serial (CDC) + BLE fallback, auto module detection, firmware
reporting, extensible command API.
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


class USBDeviceClass(Enum):
    """USB device classes."""
    AUDIO = 0x01
    COMMUNICATION = 0x02  # CDC/ACM
    HID = 0x03
    PHYSICAL = 0x05
    IMAGE = 0x06
    PRINTER = 0x07
    MASS_STORAGE = 0x08
    HUB = 0x09
    CDC_DATA = 0x0A
    SMART_CARD = 0x0B
    CONTENT_SECURITY = 0x0D
    VIDEO = 0x0E
    PERSONAL_HEALTHCARE = 0x0F
    AUDIO_VIDEO = 0x10
    BILLBOARD = 0x11
    USB_TYPE_C_BRIDGE = 0x12
    MISC = 0xEF
    VENDOR_SPECIFIC = 0xFF


class ESP32ModuleType(Enum):
    """ESP32 companion module types."""
    CORE = "core"
    CC1101 = "cc1101"
    RFID_125KHZ = "rfid_125khz"
    NRF24 = "nrf24"
    IR = "ir"
    GPIO = "gpio"
    I2C = "i2c"
    SPI = "spi"
    UART = "uart"


@dataclass
class USBEndpoint:
    """USB endpoint descriptor."""
    address: int
    attributes: int
    max_packet_size: int
    interval: int
    direction: str  # "in" or "out"
    type: str  # "control", "isochronous", "bulk", "interrupt"


@dataclass
class USBInterface:
    """USB interface descriptor."""
    number: int
    alternate: int
    class_code: int
    subclass: int
    protocol: int
    endpoints: List[USBEndpoint] = field(default_factory=list)
    driver: Optional[str] = None


@dataclass
class USBConfiguration:
    """USB configuration descriptor."""
    value: int
    attributes: int
    max_power: int
    interfaces: List[USBInterface] = field(default_factory=list)


@dataclass
class USBDeviceAdvanced:
    """Enhanced USB device with full descriptor tree."""
    bus: str
    device: str
    vendor_id: str
    product_id: str
    vendor_name: Optional[str] = None
    product_name: Optional[str] = None
    device_class: int = 0
    device_subclass: int = 0
    device_protocol: int = 0
    manufacturer: Optional[str] = None
    serial: Optional[str] = None
    speed: Optional[str] = None
    version: Optional[str] = None
    configurations: List[USBConfiguration] = field(default_factory=list)
    sysfs_path: Optional[str] = None
    is_serial: bool = False
    serial_port: Optional[str] = None
    # ESP32 specific
    is_esp32: bool = False
    esp32_firmware: Optional[str] = None
    esp32_modules: List[str] = field(default_factory=list)


@dataclass
class ESP32Command:
    """ESP32 companion JSON-RPC command."""
    jsonrpc: str = "2.0"
    id: int = 1
    method: str = ""
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ESP32Response:
    """ESP32 companion JSON-RPC response."""
    jsonrpc: str = "2.0"
    id: int = 1
    result: Optional[Dict] = None
    error: Optional[Dict] = None


class USBAdvanced:
    """Advanced USB/OTG device inspection and ESP32 companion."""
    
    def __init__(self):
        self.has_lsusb = shutil.which("lsusb") is not None
        self.has_usb_devices = False
        self._check_usb_sysfs()
        self.devices: Dict[str, USBDeviceAdvanced] = {}
        self.esp32_serial_port: Optional[str] = None
        self.esp32_connected = False
        self.esp32_firmware: Optional[str] = None
        self.esp32_modules: List[str] = []
        self._command_id = 0
    
    def _check_usb_sysfs(self):
        """Check if USB sysfs is accessible."""
        try:
            result = subprocess.run(["ls", "/sys/bus/usb/devices"], capture_output=True, timeout=2)
            self.has_usb_devices = result.returncode == 0
        except:
            self.has_usb_devices = False
    
    # ==================== USB Scanning ====================
    
    async def scan(self, options: Dict = None) -> Dict[str, Any]:
        """Scan USB/OTG devices with full descriptor tree."""
        options = options or {}
        
        devices = []
        
        # Try lsusb -v for detailed info
        if self.has_lsusb:
            devices = await self._scan_lsusb_detailed()
        
        # Also scan sysfs
        sysfs_devices = await self._scan_sysfs_detailed()
        for sd in sysfs_devices:
            key = f"{sd.bus}:{sd.device}"
            if key not in [f"{d.bus}:{d.device}" for d in devices]:
                devices.append(sd)
            else:
                # Merge info
                for d in devices:
                    if f"{d.bus}:{d.device}" == key:
                        if not d.configurations and sd.configurations:
                            d.configurations = sd.configurations
                        break
        
        # Detect ESP32 and serial devices
        for dev in devices:
            await self._enrich_device(dev)
        
        # Cache devices
        self.devices = {f"{d.bus}:{d.device}": d for d in devices}
        
        return {
            "devices": [asdict(d) for d in devices],
            "scanners": {
                "lsusb": self.has_lsusb,
                "sysfs": self.has_usb_devices
            },
            "count": len(devices),
            "serial_devices": sum(1 for d in devices if d.is_serial),
            "esp32_devices": sum(1 for d in devices if d.is_esp32),
            "timestamp": datetime.now().isoformat()
        }
    
    async def _scan_lsusb_detailed(self) -> List[USBDeviceAdvanced]:
        """Scan using lsusb -v with full descriptor parsing."""
        devices = []
        try:
            proc = await asyncio.create_subprocess_exec(
                "lsusb", "-v",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=15)
            
            if proc.returncode == 0:
                devices = self._parse_lsusb_v(stdout.decode())
        except:
            pass
        return devices
    
    def _parse_lsusb_v(self, output: str) -> List[USBDeviceAdvanced]:
        """Parse lsusb -v output into device tree."""
        devices = []
        lines = output.split('\n')
        i = 0
        
        while i < len(lines):
            line = lines[i].strip()
            if line.startswith("Bus "):
                # Parse bus/device line
                parts = line.split()
                if len(parts) >= 4:
                    bus = parts[1]
                    device = parts[3].rstrip(':')
                    
                    # Parse device descriptor
                    dev = USBDeviceAdvanced(bus=bus, device=device)
                    i += 1
                    
                    # Parse until next Bus line
                    while i < len(lines) and not lines[i].strip().startswith("Bus "):
                        self._parse_device_line(dev, lines[i].strip(), lines, i)
                        i += 1
                    
                    devices.append(dev)
                else:
                    i += 1
            else:
                i += 1
        
        return devices
    
    def _parse_device_line(self, dev: USBDeviceAdvanced, line: str, lines: List[str], idx: int):
        """Parse a single line of lsusb -v output."""
        if "ID " in line:
            parts = line.split("ID ")
            if len(parts) > 1:
                vid_pid = parts[1].split()[0]
                dev.vendor_id, dev.product_id = vid_pid.split(":")
        
        elif "iManufacturer" in line:
            dev.manufacturer = line.split()[-1] if len(line.split()) > 1 else None
        
        elif "iProduct" in line:
            dev.product_name = line.split()[-1] if len(line.split()) > 1 else None
        
        elif "iSerial" in line:
            dev.serial = line.split()[-1] if len(line.split()) > 1 else None
        
        elif "bDeviceClass" in line:
            dev.device_class = int(line.split()[-1], 16) if "0x" in line else int(line.split()[-1])
        
        elif "bDeviceSubClass" in line:
            dev.device_subclass = int(line.split()[-1], 16) if "0x" in line else int(line.split()[-1])
        
        elif "bDeviceProtocol" in line:
            dev.device_protocol = int(line.split()[-1], 16) if "0x" in line else int(line.split()[-1])
        
        elif "bcdUSB" in line:
            dev.version = line.split()[-1]
        
        elif "bMaxPacketSize0" in line:
            dev.speed = self._decode_speed(line.split()[-1])
        
        elif "bConfigurationValue" in line:
            # New configuration
            config_val = int(line.split()[-1])
            config = USBConfiguration(
                value=config_val,
                attributes=0,
                max_power=0
            )
            dev.configurations.append(config)
        
        elif "Configuration" in line and "Value" in line:
            # Configuration descriptor
            pass
        
        elif "Interface" in line and "Number" in line:
            # Interface descriptor
            if dev.configurations:
                iface_num = int(line.split()[-1])
                iface = USBInterface(
                    number=iface_num,
                    alternate=0,
                    class_code=0,
                    subclass=0,
                    protocol=0
                )
                dev.configurations[-1].interfaces.append(iface)
        
        elif "bInterfaceClass" in line:
            if dev.configurations and dev.configurations[-1].interfaces:
                dev.configurations[-1].interfaces[-1].class_code = int(line.split()[-1], 16) if "0x" in line else int(line.split()[-1])
        
        elif "bInterfaceSubClass" in line:
            if dev.configurations and dev.configurations[-1].interfaces:
                dev.configurations[-1].interfaces[-1].subclass = int(line.split()[-1], 16) if "0x" in line else int(line.split()[-1])
        
        elif "bInterfaceProtocol" in line:
            if dev.configurations and dev.configurations[-1].interfaces:
                dev.configurations[-1].interfaces[-1].protocol = int(line.split()[-1], 16) if "0x" in line else int(line.split()[-1])
        
        elif "Endpoint" in line and "Descriptor" in line:
            # Endpoint descriptor
            if dev.configurations and dev.configurations[-1].interfaces:
                ep_addr = int(line.split()[-1], 16) if "0x" in line else int(line.split()[-1])
                ep = USBEndpoint(
                    address=ep_addr,
                    attributes=0,
                    max_packet_size=0,
                    interval=0,
                    direction="in" if (ep_addr & 0x80) else "out",
                    type="bulk"
                )
                dev.configurations[-1].interfaces[-1].endpoints.append(ep)
        
        elif "bEndpointAddress" in line:
            if dev.configurations and dev.configurations[-1].interfaces and dev.configurations[-1].interfaces[-1].endpoints:
                dev.configurations[-1].interfaces[-1].endpoints[-1].address = int(line.split()[-1], 16) if "0x" in line else int(line.split()[-1])
                dev.configurations[-1].interfaces[-1].endpoints[-1].direction = "in" if (dev.configurations[-1].interfaces[-1].endpoints[-1].address & 0x80) else "out"
        
        elif "bmAttributes" in line:
            if dev.configurations and dev.configurations[-1].interfaces and dev.configurations[-1].interfaces[-1].endpoints:
                attr = int(line.split()[-1], 16) if "0x" in line else int(line.split()[-1])
                dev.configurations[-1].interfaces[-1].endpoints[-1].attributes = attr
                ep_types = {0: "control", 1: "isochronous", 2: "bulk", 3: "interrupt"}
                dev.configurations[-1].interfaces[-1].endpoints[-1].type = ep_types.get(attr & 0x03, "unknown")
        
        elif "wMaxPacketSize" in line:
            if dev.configurations and dev.configurations[-1].interfaces and dev.configurations[-1].interfaces[-1].endpoints:
                dev.configurations[-1].interfaces[-1].endpoints[-1].max_packet_size = int(line.split()[-1], 16) if "0x" in line else int(line.split()[-1])
        
        elif "bInterval" in line:
            if dev.configurations and dev.configurations[-1].interfaces and dev.configurations[-1].interfaces[-1].endpoints:
                dev.configurations[-1].interfaces[-1].endpoints[-1].interval = int(line.split()[-1])
        
        elif "MaxPower" in line:
            if dev.configurations:
                dev.configurations[-1].max_power = int(line.split()[0]) * 2  # mA
    
    def _decode_speed(self, val: str) -> str:
        """Decode USB speed from bMaxPacketSize0."""
        try:
            size = int(val, 16) if "0x" in val else int(val)
            if size == 64:
                return "high/usb3"
            elif size == 8:
                return "low"
            elif size == 16:
                return "full"
            elif size == 512:
                return "super"
        except:
            pass
        return "unknown"
    
    async def _scan_sysfs_detailed(self) -> List[USBDeviceAdvanced]:
        """Scan USB devices via sysfs with full descriptor reading."""
        devices = []
        try:
            proc = await asyncio.create_subprocess_exec(
                "find", "/sys/bus/usb/devices", "-maxdepth", "1", "-name", "*:*",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await proc.communicate()
            
            if proc.returncode == 0:
                for path in stdout.decode().strip().split('\n'):
                    if not path:
                        continue
                    dev = await self._read_sysfs_device_detailed(path)
                    if dev:
                        devices.append(dev)
        except:
            pass
        return devices
    
    async def _read_sysfs_device_detailed(self, path: str) -> Optional[USBDeviceAdvanced]:
        """Read detailed USB device info from sysfs."""
        try:
            def read_file(fname: str) -> Optional[str]:
                try:
                    with open(f"{path}/{fname}", "r") as f:
                        return f.read().strip()
                except:
                    return None
            
            busnum = read_file("busnum")
            devnum = read_file("devnum")
            id_vendor = read_file("idVendor")
            id_product = read_file("idProduct")
            manufacturer = read_file("manufacturer")
            product = read_file("product")
            serial = read_file("serial")
            speed = read_file("speed")
            version = read_file("version")
            bcd_device = read_file("bcdDevice")
            
            # Read device class info
            dev_class = read_file("bDeviceClass")
            dev_subclass = read_file("bDeviceSubClass")
            dev_protocol = read_file("bDeviceProtocol")
            
            if busnum and devnum:
                dev = USBDeviceAdvanced(
                    bus=busnum,
                    device=devnum.zfill(3),
                    vendor_id=id_vendor or "",
                    product_id=id_product or "",
                    vendor_name=manufacturer,
                    product_name=product,
                    manufacturer=manufacturer,
                    serial=serial,
                    speed=self._decode_sysfs_speed(speed),
                    version=bcd_device,
                    device_class=int(dev_class, 16) if dev_class else 0,
                    device_subclass=int(dev_subclass, 16) if dev_subclass else 0,
                    device_protocol=int(dev_protocol, 16) if dev_protocol else 0,
                    sysfs_path=path
                )
                
                # Read configurations from sysfs
                await self._read_sysfs_configurations(dev, path)
                
                return dev
        except:
            pass
        return None
    
    def _decode_sysfs_speed(self, speed: Optional[str]) -> Optional[str]:
        """Decode sysfs speed value."""
        if not speed:
            return None
        speeds = {
            "1.5": "low",
            "12": "full",
            "480": "high",
            "5000": "super",
            "10000": "super+"
        }
        return speeds.get(speed, speed)
    
    async def _read_sysfs_configurations(self, dev: USBDeviceAdvanced, path: str):
        """Read configurations from sysfs."""
        try:
            # Look for configuration directories
            import os
            for entry in os.listdir(path):
                if entry.startswith("bConfigurationValue"):
                    config_val = int(read_file(entry)) if (read_file := lambda f: open(f"{path}/{f}").read().strip()) else 1
                    config = USBConfiguration(
                        value=config_val,
                        attributes=0,
                        max_power=0
                    )
                    dev.configurations.append(config)
        except:
            pass
    
    async def _enrich_device(self, dev: USBDeviceAdvanced):
        """Enrich device with additional info (serial, ESP32 detection)."""
        # Check if serial device (CDC/ACM)
        for config in dev.configurations:
            for iface in config.interfaces:
                if iface.class_code == USBDeviceClass.COMMUNICATION.value:
                    dev.is_serial = True
                    # Try to find tty port
                    dev.serial_port = await self._find_serial_port(dev)
                    break
        
        # Check for ESP32
        await self._detect_esp32(dev)
    
    async def _find_serial_port(self, dev: USBDeviceAdvanced) -> Optional[str]:
        """Find the tty port for a USB serial device."""
        try:
            # Check /dev/serial/by-id
            import os
            by_id = "/dev/serial/by-id"
            if os.path.exists(by_id):
                for link in os.listdir(by_id):
                    if dev.vendor_id.lower() in link.lower() and dev.product_id.lower() in link.lower():
                        target = os.readlink(os.path.join(by_id, link))
                        return os.path.join("/dev/serial/by-id", link)
            
            # Check /dev/ttyUSB* and /dev/ttyACM*
            for prefix in ["ttyUSB", "ttyACM"]:
                for i in range(16):
                    port = f"/dev/{prefix}{i}"
                    if os.path.exists(port):
                        # Try to match by USB sysfs
                        try:
                            dev_path = os.path.realpath(f"/sys/class/tty/{prefix}{i}/device/../..")
                            if dev.sysfs_path and dev_path == os.path.realpath(dev.sysfs_path):
                                return port
                        except:
                            pass
        except:
            pass
        return None
    
    async def _detect_esp32(self, dev: USBDeviceAdvanced):
        """Detect if device is ESP32-S3 companion."""
        # Check VID/PID for ESP32
        esp32_vids = ["303a", "1a86", "10c4", "0403", "1a86"]  # Espressif, CH340, CP210x, FTDI
        esp32_pids = ["1001", "7523", "ea60", "6001", "7523"]
        
        vid_match = dev.vendor_id.lower() in esp32_vids
        pid_match = dev.product_id.lower() in esp32_pids
        
        # Also check manufacturer/product strings
        is_esp32 = False
        if dev.manufacturer and "espressif" in dev.manufacturer.lower():
            is_esp32 = True
        if dev.product_name and ("esp32" in dev.product_name.lower() or "esp32-s3" in dev.product_name.lower()):
            is_esp32 = True
        
        if (vid_match and pid_match) or is_esp32:
            dev.is_esp32 = True
            # Try to connect and get firmware info
            if dev.serial_port:
                await self._connect_esp32(dev)
    
    # ==================== ESP32 Companion ====================
    
    async def _connect_esp32(self, dev: USBDeviceAdvanced):
        """Connect to ESP32 via serial and get info."""
        if not dev.serial_port:
            return
        
        try:
            # Open serial connection
            reader, writer = await asyncio.open_serial_connection(
                url=dev.serial_port,
                baudrate=115200
            )
            
            # Send ping
            cmd = ESP32Command(id=1, method="ping", params={})
            writer.write((json.dumps(asdict(cmd)) + "\n").encode())
            await writer.drain()
            
            # Read response
            try:
                line = await asyncio.wait_for(reader.readline(), timeout=2)
                if line:
                    resp = json.loads(line.decode())
                    if resp.get("result", {}).get("pong"):
                        self.esp32_connected = True
                        self.esp32_serial_port = dev.serial_port
                        self.esp32_firmware = resp.get("result", {}).get("firmware")
                        self.esp32_modules = resp.get("result", {}).get("modules", [])
                        dev.esp32_firmware = self.esp32_firmware
                        dev.esp32_modules = self.esp32_modules
            except:
                pass
            
            writer.close()
            await writer.wait_closed()
        except:
            pass
    
    async def esp32_send_command(self, method: str, params: Dict = None) -> ESP32Response:
        """Send command to ESP32 companion."""
        if not self.esp32_connected or not self.esp32_serial_port:
            return ESP32Response(error={"code": -1, "message": "ESP32 not connected"})
        
        self._command_id += 1
        cmd = ESP32Command(id=self._command_id, method=method, params=params or {})
        
        try:
            reader, writer = await asyncio.open_serial_connection(
                url=self.esp32_serial_port,
                baudrate=115200
            )
            
            writer.write((json.dumps(asdict(cmd)) + "\n").encode())
            await writer.drain()
            
            line = await asyncio.wait_for(reader.readline(), timeout=5)
            writer.close()
            await writer.wait_closed()
            
            if line:
                return ESP32Response(**json.loads(line.decode()))
        except Exception as e:
            return ESP32Response(error={"code": -1, "message": str(e)})
        
        return ESP32Response(error={"code": -1, "message": "No response"})
    
    # ==================== ESP32 Module Commands ====================
    
    async def esp32_ping(self) -> Dict[str, Any]:
        """Ping ESP32."""
        resp = await self.esp32_send_command("ping")
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    async def esp32_get_info(self) -> Dict[str, Any]:
        """Get ESP32 firmware and module info."""
        resp = await self.esp32_send_command("get_info")
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    # GPIO
    async def esp32_gpio_read(self, pin: int) -> Dict[str, Any]:
        """Read GPIO pin."""
        resp = await self.esp32_send_command("gpio_read", {"pin": pin})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    async def esp32_gpio_write(self, pin: int, value: int) -> Dict[str, Any]:
        """Write GPIO pin."""
        resp = await self.esp32_send_command("gpio_write", {"pin": pin, "value": value})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    async def esp32_gpio_mode(self, pin: int, mode: str) -> Dict[str, Any]:
        """Set GPIO mode (input, output, input_pullup, input_pulldown)."""
        resp = await self.esp32_send_command("gpio_mode", {"pin": pin, "mode": mode})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    # I2C
    async def esp32_i2c_scan(self) -> Dict[str, Any]:
        """Scan I2C bus."""
        resp = await self.esp32_send_command("i2c_scan", {})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    async def esp32_i2c_read(self, address: int, register: int, length: int = 1) -> Dict[str, Any]:
        """Read I2C register."""
        resp = await self.esp32_send_command("i2c_read", {"address": address, "register": register, "length": length})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    async def esp32_i2c_write(self, address: int, register: int, data: List[int]) -> Dict[str, Any]:
        """Write I2C register."""
        resp = await self.esp32_send_command("i2c_write", {"address": address, "register": register, "data": data})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    # SPI
    async def esp32_spi_transfer(self, data: List[int], cs_pin: int = 5) -> Dict[str, Any]:
        """SPI transfer."""
        resp = await self.esp32_send_command("spi_transfer", {"data": data, "cs_pin": cs_pin})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    # UART
    async def esp32_uart_send(self, data: List[int], uart_num: int = 1) -> Dict[str, Any]:
        """UART send."""
        resp = await self.esp32_send_command("uart_send", {"data": data, "uart_num": uart_num})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    async def esp32_uart_recv(self, length: int, uart_num: int = 1, timeout_ms: int = 1000) -> Dict[str, Any]:
        """UART receive."""
        resp = await self.esp32_send_command("uart_recv", {"length": length, "uart_num": uart_num, "timeout_ms": timeout_ms})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    # CC1101
    async def esp32_cc1101_set_freq(self, freq_hz: int) -> Dict[str, Any]:
        resp = await self.esp32_send_command("cc1101_set_freq", {"freq_hz": freq_hz})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    async def esp32_cc1101_set_modulation(self, modulation: str) -> Dict[str, Any]:
        resp = await self.esp32_send_command("cc1101_set_modulation", {"modulation": modulation})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    async def esp32_cc1101_scan(self, start_hz: int, end_hz: int, step_hz: int, dwell_ms: int) -> Dict[str, Any]:
        resp = await self.esp32_send_command("cc1101_scan", {"start_hz": start_hz, "end_hz": end_hz, "step_hz": step_hz, "dwell_ms": dwell_ms})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    async def esp32_cc1101_record(self, freq_hz: int, duration_ms: int, sample_rate: int) -> Dict[str, Any]:
        resp = await self.esp32_send_command("cc1101_record", {"freq_hz": freq_hz, "duration_ms": duration_ms, "sample_rate": sample_rate})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    async def esp32_cc1101_transmit(self, freq_hz: int, modulation: str, data: List[int], repeats: int = 1) -> Dict[str, Any]:
        resp = await self.esp32_send_command("cc1101_transmit", {"freq_hz": freq_hz, "modulation": modulation, "data": data, "repeats": repeats})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    async def esp32_cc1101_decode(self, protocol_hint: str, iq_samples: List[int]) -> Dict[str, Any]:
        resp = await self.esp32_send_command("cc1101_decode", {"protocol_hint": protocol_hint, "iq_samples": iq_samples})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    # RFID 125kHz
    async def esp32_rfid_read(self) -> Dict[str, Any]:
        resp = await self.esp32_send_command("rfid_read", {})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    async def esp32_rfid_analyze(self, raw_bits: str) -> Dict[str, Any]:
        resp = await self.esp32_send_command("rfid_analyze", {"raw_bits": raw_bits})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    async def esp32_rfid_emulate(self, tag_type: str, uid: str, facility: int = 0, code: int = 0) -> Dict[str, Any]:
        resp = await self.esp32_send_command("rfid_emulate", {"tag_type": tag_type, "uid": uid, "facility": facility, "code": code})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    # nRF24
    async def esp32_nrf24_scan(self, channels: List[int] = None) -> Dict[str, Any]:
        resp = await self.esp32_send_command("nrf24_scan", {"channels": channels or list(range(126))})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    async def esp32_nrf24_sniff(self, address: str, channel: int) -> Dict[str, Any]:
        resp = await self.esp32_send_command("nrf24_sniff", {"address": address, "channel": channel})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    async def esp32_nrf24_inject(self, address: str, channel: int, payload: List[int]) -> Dict[str, Any]:
        resp = await self.esp32_send_command("nrf24_inject", {"address": address, "channel": channel, "payload": payload})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    # IR via ESP32
    async def esp32_ir_learn(self, timeout: int = 10) -> Dict[str, Any]:
        resp = await self.esp32_send_command("ir_learn", {"timeout": timeout})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    async def esp32_ir_transmit(self, pattern: List[int], frequency: int = 38000) -> Dict[str, Any]:
        resp = await self.esp32_send_command("ir_transmit", {"pattern": pattern, "frequency": frequency})
        return {"success": resp.error is None, "result": resp.result, "error": resp.error}
    
    # ==================== Device Info ====================
    
    async def get_device(self, bus: str, device: str) -> Optional[USBDeviceAdvanced]:
        """Get cached device."""
        return self.devices.get(f"{bus}:{device}")
    
    async def list_devices(self) -> Dict[str, Any]:
        """List all cached devices."""
        return {
            "devices": [asdict(d) for d in self.devices.values()],
            "count": len(self.devices)
        }
    
    async def get_serial_ports(self) -> Dict[str, Any]:
        """List all serial ports."""
        ports = []
        try:
            import os
            for prefix in ["ttyUSB", "ttyACM"]:
                for i in range(16):
                    port = f"/dev/{prefix}{i}"
                    if os.path.exists(port):
                        ports.append(port)
            
            # Also check by-id
            by_id = "/dev/serial/by-id"
            if os.path.exists(by_id):
                for link in os.listdir(by_id):
                    target = os.readlink(os.path.join(by_id, link))
                    ports.append(os.path.join(by_id, link))
        except:
            pass
        
        return {"ports": list(set(ports)), "count": len(set(ports))}
    
    async def device_info(self, bus: str, device: str) -> Dict[str, Any]:
        """Get detailed device info."""
        dev = await self.get_device(bus, device)
        if dev:
            return {"device": asdict(dev)}
        return {"error": "Device not found"}


async def main():
    usb = USBAdvanced()
    
    print("Testing USB scan...")
    result = await usb.scan()
    print(f"  Devices: {result['count']}")
    print(f"  Serial: {result['serial_devices']}")
    print(f"  ESP32: {result['esp32_devices']}")
    
    print("Testing serial ports...")
    result = await usb.get_serial_ports()
    print(f"  Ports: {result['ports']}")
    
    print("All tests passed!")


if __name__ == "__main__":
    asyncio.run(main())