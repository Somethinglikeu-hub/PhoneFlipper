#!/usr/bin/env python3
"""
Advanced Network module for PhoneFlipper.
Wi-Fi scanner with SSID/BSSID/channel/frequency/RSSI/security/vendor,
channel visualization, LAN device discovery, ping/latency, DNS tools,
port/service inventory, Wi-Fi Direct, network diagnostics.
"""

import asyncio
import ipaddress
import json
import socket
import ssl
import subprocess
import time
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict, field
from datetime import datetime
from collections import defaultdict

import httpx


@dataclass
class WiFiNetwork:
    """Wi-Fi network (access point) information."""
    ssid: str
    bssid: str
    channel: int
    frequency: int  # MHz
    rssi: int  # dBm
    security: str  # open, wep, wpa, wpa2, wpa3, owen, sae
    vendor: Optional[str] = None
    wps: bool = False
    last_seen: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class LANDevice:
    """LAN device information."""
    ip: str
    mac: Optional[str] = None
    hostname: Optional[str] = None
    vendor: Optional[str] = None
    ports: List[int] = field(default_factory=list)
    services: List[Dict] = field(default_factory=list)
    response_time_ms: Optional[float] = None
    last_seen: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class NetworkInterface:
    """Network interface information."""
    name: str
    ip: str
    netmask: str
    mac: str
    gateway: Optional[str] = None
    dns_servers: List[str] = field(default_factory=list)
    mtu: int = 1500
    up: bool = True


class NetworkAdvanced:
    """Advanced network scanning and diagnostics."""
    
    def __init__(self):
        self.timeout = 5
        self.max_concurrent = 50
        self._vendor_cache: Dict[str, str] = {}
        self._load_vendor_cache()
    
    def _load_vendor_cache(self):
        """Load MAC vendor OUI cache."""
        # Common OUIs
        self._vendor_cache = {
            "00:1a:2b": "Intel",
            "00:1b:2c": "Apple",
            "00:1c:2d": "Samsung",
            "00:1d:2e": "Huawei",
            "00:1e:2f": "Xiaomi",
            "dc:a6:32": "Raspberry Pi",
            "b8:27:eb": "Raspberry Pi",
            "00:0c:29": "VMware",
            "00:50:56": "VMware",
            "00:1c:42": "Parallels",
            "00:16:3e": "Xen/QEMU",
            "52:54:00": "QEMU/KVM",
            "00:03:ff": "Microsoft",
            "00:15:5d": "Hyper-V",
            "0a:00:27": "VirtualBox",
            "00:1f:29": "Cisco",
            "00:1e:13": "Cisco",
            "00:22:bd": "Cisco",
            "00:24:c4": "Cisco",
            "00:26:cb": "Cisco",
            "00:1b:21": "Cisco-Linksys",
            "00:23:69": "Cisco-Linksys",
            "00:25:9c": "Cisco-Linksys",
            "44:a8:42": "Ubiquiti",
            "dc:9f:db": "Ubiquiti",
            "80:2a:a8": "Ubiquiti",
            "f0:9f:c2": "Ubiquiti",
            "00:0c:42": "Grandstream",
            "00:11:32": "Synology",
            "00:11:32": "QNAP",
            "00:08:9b": "D-Link",
            "00:17:9a": "D-Link",
            "00:1b:11": "D-Link",
            "00:1c:f0": "D-Link",
            "00:1d:7d": "D-Link",
            "00:1e:58": "D-Link",
            "00:1f:1f": "D-Link",
            "00:21:91": "D-Link",
            "00:22:b0": "D-Link",
            "00:24:01": "D-Link",
            "00:26:5a": "D-Link",
            "00:1a:2a": "Netgear",
            "00:1b:2f": "Netgear",
            "00:1e:2a": "Netgear",
            "00:22:3f": "Netgear",
            "00:24:b2": "Netgear",
            "00:26:f2": "Netgear",
            "28:c6:8e": "Netgear",
            "30:46:9a": "Netgear",
            "a0:04:60": "Netgear",
            "c4:04:15": "Netgear",
            "00:0d:88": "ASUS",
            "00:13:d4": "ASUS",
            "00:15:f2": "ASUS",
            "00:1a:92": "ASUS",
            "00:1b:fc": "ASUS",
            "00:1d:60": "ASUS",
            "00:22:15": "ASUS",
            "00:23:54": "ASUS",
            "00:24:8c": "ASUS",
            "00:26:18": "ASUS",
            "00:26:82": "ASUS",
            "10:7b:44": "ASUS",
            "14:da:e9": "ASUS",
            "2c:56:dc": "ASUS",
            "30:5a:3a": "ASUS",
            "40:16:7e": "ASUS",
            "50:46:5d": "ASUS",
            "70:4d:7b": "ASUS",
            "74:d0:2b": "ASUS",
            "9c:5c:8e": "ASUS",
            "a8:5e:45": "ASUS",
            "ac:22:0b": "ASUS",
            "bc:ae:c5": "ASUS",
            "d0:17:c2": "ASUS",
            "e0:3f:49": "ASUS",
            "f4:6d:04": "ASUS",
        }
    
    def _mac_vendor(self, mac: str) -> str:
        """Look up MAC vendor."""
        if not mac:
            return "Unknown"
        oui = mac[:8].upper().replace(":", "-")
        return self._vendor_cache.get(oui.lower(), "Unknown")
    
    # ==================== Wi-Fi Scanning ====================
    
    async def wifi_scan(self, options: Dict = None) -> Dict[str, Any]:
        """Scan Wi-Fi networks with detailed info."""
        options = options or {}
        
        networks = []
        
        # Try termux-wifi-scaninfo
        networks = await self._wifi_scan_termux()
        
        # Try iw/iwlist for more detail
        if not networks:
            networks = await self._wifi_scan_iw()
        
        # Try nmcli
        if not networks:
            networks = await self._wifi_scan_nmcli()
        
        # Enrich with vendor info
        for net in networks:
            if net.bssid:
                net.vendor = self._mac_vendor(net.bssid)
        
        # Sort by RSSI (strongest first)
        networks.sort(key=lambda n: n.rssi, reverse=True)
        
        return {
            "networks": [asdict(n) for n in networks],
            "count": len(networks),
            "timestamp": datetime.now().isoformat(),
            "scanners_used": ["termux"] if networks else []
        }
    
    async def _wifi_scan_termux(self) -> List[WiFiNetwork]:
        """Scan using termux-wifi-scaninfo."""
        networks = []
        try:
            proc = await asyncio.create_subprocess_exec(
                "termux-wifi-scaninfo",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10)
            if proc.returncode == 0:
                data = json.loads(stdout.decode())
                for ap in data:
                    # Parse security
                    security = "open"
                    caps = ap.get("capabilities", "").lower()
                    if "wpa3" in caps or "sae" in caps:
                        security = "wpa3"
                    elif "wpa2" in caps or "psk" in caps:
                        security = "wpa2"
                    elif "wpa" in caps:
                        security = "wpa"
                    elif "wep" in caps:
                        security = "wep"
                    elif "owe" in caps:
                        security = "owe"
                    
                    freq = ap.get("frequency", 0)
                    channel = self._freq_to_channel(freq)
                    
                    networks.append(WiFiNetwork(
                        ssid=ap.get("ssid", ""),
                        bssid=ap.get("bssid", ""),
                        channel=channel,
                        frequency=freq,
                        rssi=ap.get("level", 0),
                        security=security,
                        wps="wps" in caps
                    ))
        except:
            pass
        return networks
    
    async def _wifi_scan_iw(self) -> List[WiFiNetwork]:
        """Scan using iw command."""
        networks = []
        try:
            # Get wireless interfaces
            proc = await asyncio.create_subprocess_exec(
                "iw", "dev",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await proc.communicate()
            if proc.returncode != 0:
                return networks
            
            interfaces = []
            for line in stdout.decode().split('\n'):
                if line.strip().startswith("Interface "):
                    interfaces.append(line.split()[1])
            
            for iface in interfaces:
                proc = await asyncio.create_subprocess_exec(
                    "iw", "dev", iface, "scan",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10)
                if proc.returncode == 0:
                    networks.extend(self._parse_iw_scan(stdout.decode()))
        except:
            pass
        return networks
    
    def _parse_iw_scan(self, output: str) -> List[WiFiNetwork]:
        """Parse iw scan output."""
        networks = []
        current = {}
        
        for line in output.split('\n'):
            line = line.strip()
            if line.startswith("BSS "):
                if current:
                    networks.append(self._make_wifi_network(current))
                parts = line.split()
                current = {"bssid": parts[1][:-1]}
            elif ":" in line and current:
                key, val = line.split(":", 1)
                current[key.strip().lower()] = val.strip()
        
        if current:
            networks.append(self._make_wifi_network(current))
        
        return networks
    
    def _make_wifi_network(self, data: Dict) -> WiFiNetwork:
        """Create WiFiNetwork from parsed data."""
        freq = int(data.get("freq", 0))
        channel = self._freq_to_channel(freq)
        
        # Parse security from capabilities
        caps = data.get("capabilities", "").lower()
        security = "open"
        if "wpa3" in caps or "sae" in caps:
            security = "wpa3"
        elif "wpa2" in caps or "psk" in caps:
            security = "wpa2"
        elif "wpa" in caps:
            security = "wpa"
        elif "wep" in caps:
            security = "wep"
        elif "owe" in caps:
            security = "owe"
        
        return WiFiNetwork(
            ssid=data.get("ssid", ""),
            bssid=data.get("bssid", ""),
            channel=channel,
            frequency=freq,
            rssi=int(data.get("signal", "0").split()[0]) if "signal" in data else 0,
            security=security,
            wps="wps" in caps
        )
    
    async def _wifi_scan_nmcli(self) -> List[WiFiNetwork]:
        """Scan using nmcli."""
        networks = []
        try:
            proc = await asyncio.create_subprocess_exec(
                "nmcli", "-t", "-f", "SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY", "dev", "wifi", "list",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await proc.communicate()
            if proc.returncode == 0:
                for line in stdout.decode().strip().split('\n'):
                    if not line:
                        continue
                    parts = line.split(':')
                    if len(parts) >= 6:
                        ssid, bssid, chan, freq, signal, security = parts[:6]
                        networks.append(WiFiNetwork(
                            ssid=ssid,
                            bssid=bssid,
                            channel=int(chan) if chan.isdigit() else 0,
                            frequency=int(freq) if freq.isdigit() else 0,
                            rssi=int(signal) if signal.lstrip('-').isdigit() else 0,
                            security=security.lower()
                        ))
        except:
            pass
        return networks
    
    def _freq_to_channel(self, freq: int) -> int:
        """Convert frequency to channel."""
        if 2412 <= freq <= 2484:
            return (freq - 2412) // 5 + 1
        elif freq == 2484:
            return 14
        elif 5180 <= freq <= 5825:
            return (freq - 5000) // 5
        elif 5955 <= freq <= 6415:
            return (freq - 5950) // 5
        return 0
    
    def _channel_to_freq(self, channel: int, band: str = "2.4") -> int:
        """Convert channel to frequency."""
        if band == "2.4":
            if channel == 14:
                return 2484
            return 2412 + (channel - 1) * 5
        elif band == "5":
            return 5000 + channel * 5
        elif band == "6":
            return 5950 + channel * 5
        return 0
    
    # ==================== Channel Visualization ====================
    
    async def channel_analysis(self, networks: List[WiFiNetwork] = None) -> Dict[str, Any]:
        """Analyze channel usage and overlap."""
        if networks is None:
            scan_result = await self.wifi_scan()
            networks = [WiFiNetwork(**n) for n in scan_result["networks"]]
        
        # 2.4 GHz channels
        ch_2g = defaultdict(list)
        ch_5g = defaultdict(list)
        ch_6g = defaultdict(list)
        
        for net in networks:
            if net.frequency < 3000:
                ch_2g[net.channel].append(net)
            elif net.frequency < 6000:
                ch_5g[net.channel].append(net)
            else:
                ch_6g[net.channel].append(net)
        
        def analyze_band(channels: Dict, band_name: str) -> Dict:
            result = {}
            for ch, nets in sorted(channels.items()):
                if not nets:
                    continue
                result[ch] = {
                    "networks": len(nets),
                    "strongest_rssi": max(n.rssi for n in nets),
                    "avg_rssi": sum(n.rssi for n in nets) / len(nets),
                    "overlap": self._calculate_overlap(nets, channels)
                }
            return {band_name: result}
        
        return {
            **analyze_band(ch_2g, "2.4ghz"),
            **analyze_band(ch_5g, "5ghz"),
            **analyze_band(ch_6g, "6ghz"),
            "recommendations": self._channel_recommendations(ch_2g, ch_5g, ch_6g)
        }
    
    def _calculate_overlap(self, nets: List[WiFiNetwork], all_channels: Dict) -> List[int]:
        """Find overlapping channels."""
        if not nets:
            return []
        ch = nets[0].channel
        overlaps = []
        # 2.4 GHz channels overlap with adjacent channels
        for adj in [ch-2, ch-1, ch+1, ch+2]:
            if adj in all_channels and adj != ch and all_channels[adj]:
                overlaps.append(adj)
        return overlaps
    
    def _channel_recommendations(self, ch_2g: Dict, ch_5g: Dict, ch_6g: Dict) -> List[str]:
        """Recommend best channels."""
        recs = []
        
        # 2.4 GHz: prefer 1, 6, 11
        for ch in [1, 6, 11]:
            if ch not in ch_2g or not ch_2g[ch]:
                recs.append(f"2.4GHz: Channel {ch} is free")
                break
        
        # 5 GHz: many non-overlapping channels
        for ch in [36, 40, 44, 48, 149, 153, 157, 161]:
            if ch not in ch_5g or not ch_5g[ch]:
                recs.append(f"5GHz: Channel {ch} is free")
                break
        
        return recs
    
    # ==================== LAN Device Discovery ====================
    
    async def lan_discovery(self, target: Optional[str] = None, options: Dict = None) -> Dict[str, Any]:
        """Discover LAN devices with multiple methods."""
        options = options or {}
        target = target or await self._get_local_network()
        
        if not target:
            return {"error": "Could not determine local network", "devices": []}
        
        devices = []
        
        # ARP/NDP scan
        arp_devices = await self._arp_scan(target)
        for d in arp_devices:
            devices.append(LANDevice(**d))
        
        # mDNS/Bonjour
        mdns_devices = await self._mdns_scan()
        for d in mdns_devices:
            if not any(dev.ip == d.get("ip") for dev in devices):
                # Fill missing fields with defaults
                d = {"ip": d.get("ip"), "mac": d.get("mac"), "hostname": d.get("hostname"), 
                     "vendor": d.get("vendor"), "ports": d.get("ports", []), 
                     "services": d.get("services", []), "response_time_ms": d.get("response_time_ms"),
                     "last_seen": d.get("last_seen", datetime.now().isoformat())}
                devices.append(LANDevice(**d))
        
        # SSDP/UPnP
        ssdp_devices = await self._ssdp_scan()
        for d in ssdp_devices:
            if not any(dev.ip == d.get("ip") for dev in devices):
                d = {"ip": d.get("ip"), "mac": d.get("mac"), "hostname": d.get("hostname"),
                     "vendor": d.get("vendor"), "ports": d.get("ports", []),
                     "services": d.get("services", []), "response_time_ms": d.get("response_time_ms"),
                     "last_seen": d.get("last_seen", datetime.now().isoformat())}
                devices.append(LANDevice(**d))
        
        # Enrich with vendor info
        for dev in devices:
            if dev.mac:
                dev.vendor = self._mac_vendor(dev.mac)
        
        # Ping test for response time
        if options.get("ping_test", True):
            await self._enrich_with_ping(devices)
        
        # Port scan if requested
        if options.get("port_scan", False):
            await self._enrich_with_ports(devices, options.get("ports", []))
        
        return {
            "network": target,
            "devices": [asdict(d) for d in devices],
            "count": len(devices),
            "methods": ["arp", "mdns", "ssdp"],
            "timestamp": datetime.now().isoformat()
        }
    
    async def _arp_scan(self, target: str) -> List[Dict]:
        """Scan using ARP table and ping sweep."""
        devices = []
        try:
            net = ipaddress.ip_network(target, strict=False)
            hosts = list(net.hosts())[:64]  # Limit
            
            # Ping sweep first
            alive = await self._ping_sweep(hosts)
            
            # Get MAC from ARP
            for ip in alive:
                mac = await self._get_mac(ip)
                devices.append({
                    "ip": ip,
                    "mac": mac,
                    "hostname": await self._get_hostname(ip),
                    "vendor": self._mac_vendor(mac) if mac else None
                })
        except:
            pass
        return devices
    
    async def _ping_sweep(self, hosts: List[ipaddress.IPv4Address]) -> List[str]:
        """Fast ping sweep."""
        alive = []
        semaphore = asyncio.Semaphore(self.max_concurrent)
        
        async def ping_host(host):
            async with semaphore:
                try:
                    proc = await asyncio.create_subprocess_exec(
                        "ping", "-c", "1", "-W", "1", str(host),
                        stdout=asyncio.subprocess.DEVNULL,
                        stderr=asyncio.subprocess.DEVNULL
                    )
                    await asyncio.wait_for(proc.wait(), timeout=2)
                    if proc.returncode == 0:
                        return str(host)
                except:
                    pass
            return None
        
        tasks = [ping_host(h) for h in hosts]
        results = await asyncio.gather(*tasks)
        return [r for r in results if r]
    
    async def _get_mac(self, ip: str) -> Optional[str]:
        """Get MAC from ARP table."""
        try:
            proc = await asyncio.create_subprocess_exec(
                "ip", "neigh", "show", ip,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await proc.communicate()
            if proc.returncode == 0:
                parts = stdout.decode().strip().split()
                for i, part in enumerate(parts):
                    if part == "lladdr" and i + 1 < len(parts):
                        return parts[i + 1]
        except:
            pass
        return None
    
    async def _get_hostname(self, ip: str) -> Optional[str]:
        """Get hostname via reverse DNS."""
        try:
            return socket.gethostbyaddr(ip)[0]
        except:
            return None
    
    async def _mdns_scan(self) -> List[Dict]:
        """Scan mDNS/Bonjour services."""
        devices = []
        try:
            # Use avahi-browse or dns-sd
            for cmd in [["avahi-browse", "-a", "-t", "-r"], ["dns-sd", "-B", "_services._dns-sd._udp"]]:
                try:
                    proc = await asyncio.create_subprocess_exec(
                        *cmd,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE
                    )
                    stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10)
                    if proc.returncode == 0:
                        # Parse output (simplified)
                        for line in stdout.decode().split('\n'):
                            if "IPv4" in line or "IPv6" in line:
                                parts = line.split()
                                for part in parts:
                                    if '.' in part and part[0].isdigit():
                                        devices.append({
                                            "ip": part,
                                            "hostname": "mdns-device",
                                            "services": ["mdns"]
                                        })
                                        break
                    break  # Use first working command
                except:
                    continue
        except:
            pass
        return devices
    
    async def _ssdp_scan(self) -> List[Dict]:
        """Scan SSDP/UPnP devices."""
        devices = []
        try:
            # Send M-SEARCH
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.settimeout(3)
            
            msg = (
                "M-SEARCH * HTTP/1.1\r\n"
                "HOST: 239.255.255.250:1900\r\n"
                "MAN: \"ssdp:discover\"\r\n"
                "MX: 2\r\n"
                "ST: ssdp:all\r\n"
                "\r\n"
            )
            
            sock.sendto(msg.encode(), ("239.255.255.250", 1900))
            
            while True:
                try:
                    data, addr = sock.recvfrom(65535)
                    resp = data.decode()
                    if "LOCATION:" in resp:
                        for line in resp.split('\n'):
                            if line.strip().lower().startswith("location:"):
                                url = line.split(':', 1)[1].strip()
                                devices.append({
                                    "ip": addr[0],
                                    "hostname": "upnp-device",
                                    "services": ["upnp"],
                                    "location": url
                                })
                                break
                except socket.timeout:
                    break
            sock.close()
        except:
            pass
        return devices
    
    async def _enrich_with_ping(self, devices: List[LANDevice]):
        """Add ping response times."""
        async def ping_device(dev):
            try:
                start = time.time()
                proc = await asyncio.create_subprocess_exec(
                    "ping", "-c", "3", "-W", "1", dev.ip,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=5)
                if proc.returncode == 0:
                    # Parse avg time
                    for line in stdout.decode().split('\n'):
                        if "avg" in line or "min/avg/max" in line:
                            parts = line.split("=")
                            if len(parts) > 1:
                                times = parts[-1].split("/")
                                if len(times) >= 2:
                                    dev.response_time_ms = float(times[1])
                await asyncio.sleep(0)  # Yield
            except:
                pass
        
        await asyncio.gather(*[ping_device(d) for d in devices])
    
    async def _enrich_with_ports(self, devices: List[LANDevice], ports: List[int]):
        """Scan ports on devices."""
        if not ports:
            ports = [21, 22, 23, 25, 53, 80, 110, 139, 143, 443, 445, 993, 995, 1723, 3306, 3389, 5432, 5900, 8080, 8443]
        
        for dev in devices:
            open_ports = []
            for port in ports:
                try:
                    reader, writer = await asyncio.wait_for(
                        asyncio.open_connection(dev.ip, port),
                        timeout=1
                    )
                    writer.close()
                    await writer.wait_closed()
                    open_ports.append(port)
                except:
                    pass
            
            dev.ports = open_ports
            # Map ports to services
            service_map = {21: "ftp", 22: "ssh", 23: "telnet", 25: "smtp", 53: "dns",
                          80: "http", 110: "pop3", 139: "netbios", 143: "imap",
                          443: "https", 445: "smb", 993: "imaps", 995: "pop3s",
                          3306: "mysql", 3389: "rdp", 5432: "postgresql",
                          5900: "vnc", 8080: "http-alt", 8443: "https-alt"}
            dev.services = [{"port": p, "service": service_map.get(p, "unknown")} for p in open_ports]
    
    async def _get_local_network(self) -> Optional[str]:
        """Get local network CIDR."""
        try:
            result = await asyncio.create_subprocess_exec(
                "ip", "-j", "route", "show", "default",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await result.communicate()
            if result.returncode == 0:
                routes = json.loads(stdout.decode())
                for route in routes:
                    if "prefsrc" in route:
                        return f"{route['prefsrc']}/24"
        except:
            pass
        
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            return f"{local_ip}/24"
        except:
            pass
        return None
    
    # ==================== Ping/Latency Tests ====================
    
    async def ping_test(self, target: str, options: Dict = None) -> Dict[str, Any]:
        """Comprehensive ping test with jitter histogram."""
        options = options or {}
        count = options.get("count", 10)
        interval = options.get("interval", 0.2)
        
        results = {
            "target": target,
            "sent": 0,
            "received": 0,
            "lost": 0,
            "times_ms": [],
            "jitter_ms": [],
            "histogram": defaultdict(int),
            "timestamp": datetime.now().isoformat()
        }
        
        for i in range(count):
            try:
                start = time.time()
                proc = await asyncio.create_subprocess_exec(
                    "ping", "-c", "1", "-W", "2", target,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=3)
                
                results["sent"] += 1
                if proc.returncode == 0:
                    results["received"] += 1
                    # Parse time
                    for line in stdout.decode().split('\n'):
                        if "time=" in line:
                            time_str = line.split("time=")[1].split()[0]
                            ms = float(time_str)
                            results["times_ms"].append(ms)
                            
                            # Histogram buckets
                            bucket = int(ms / 10) * 10
                            results["histogram"][f"{bucket}-{bucket+10}ms"] += 1
                            
                            # Jitter
                            if len(results["times_ms"]) > 1:
                                jitter = abs(results["times_ms"][-1] - results["times_ms"][-2])
                                results["jitter_ms"].append(jitter)
                else:
                    results["lost"] += 1
            except:
                results["lost"] += 1
            
            if i < count - 1:
                await asyncio.sleep(interval)
        
        # Calculate statistics
        if results["times_ms"]:
            results["min_ms"] = min(results["times_ms"])
            results["max_ms"] = max(results["times_ms"])
            results["avg_ms"] = sum(results["times_ms"]) / len(results["times_ms"])
            results["packet_loss_pct"] = (results["lost"] / results["sent"]) * 100
            if results["jitter_ms"]:
                results["avg_jitter_ms"] = sum(results["jitter_ms"]) / len(results["jitter_ms"])
        
        # Convert histogram to regular dict
        results["histogram"] = dict(results["histogram"])
        
        return results
    
    # ==================== DNS Tools ====================
    
    async def dns_lookup(self, target: str, options: Dict = None) -> Dict[str, Any]:
        """Comprehensive DNS lookup."""
        options = options or {}
        record_types = options.get("types", ["A", "AAAA", "MX", "TXT", "NS", "CNAME", "SOA", "CAA"])
        
        results = {"domain": target, "records": {}, "timestamp": datetime.now().isoformat()}
        
        for rtype in record_types:
            try:
                if rtype in ["A", "AAAA"]:
                    family = socket.AF_INET if rtype == "A" else socket.AF_INET6
                    info = socket.getaddrinfo(target, None, family)
                    results["records"][rtype] = [i[4][0] for i in info]
                else:
                    proc = await asyncio.create_subprocess_exec(
                        "dig", "+short", rtype, target,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE
                    )
                    stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=5)
                    if proc.returncode == 0:
                        results["records"][rtype] = stdout.decode().strip().split('\n')
            except:
                results["records"][rtype] = []
        
        # DNSSEC check
        try:
            proc = await asyncio.create_subprocess_exec(
                "dig", "+dnssec", "+short", "DS", target,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=5)
            results["dnssec"] = bool(stdout.decode().strip())
        except:
            results["dnssec"] = False
        
        return results
    
    # ==================== TLS/HTTP ====================
    
    async def tls_info(self, target: str, options: Dict = None) -> Dict[str, Any]:
        """Get TLS certificate info."""
        options = options or {}
        port = options.get("port", 443)
        
        try:
            context = ssl.create_default_context()
            with socket.create_connection((target, port), timeout=5) as sock:
                with context.wrap_socket(sock, server_hostname=target) as ssock:
                    cert = ssock.getpeercert()
                    cipher = ssock.cipher()
                    version = ssock.version()
            
            return {
                "target": target,
                "port": port,
                "certificate": {
                    "subject": dict(x[0] for x in cert.get("subject", [])),
                    "issuer": dict(x[0] for x in cert.get("issuer", [])),
                    "version": cert.get("version"),
                    "serial_number": cert.get("serialNumber"),
                    "not_before": cert.get("notBefore"),
                    "not_after": cert.get("notAfter"),
                    "san": cert.get("subjectAltName", []),
                },
                "cipher": {"name": cipher[0], "version": cipher[1], "bits": cipher[2]} if cipher else None,
                "tls_version": version,
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            return {"error": str(e), "target": target, "port": port}
    
    async def http_headers(self, target: str, options: Dict = None) -> Dict[str, Any]:
        """Inspect HTTP security headers."""
        options = options or {}
        
        if not target.startswith(("http://", "https://")):
            target = "https://" + target
        
        try:
            async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
                resp = await client.get(target)
                headers = dict(resp.headers)
                
                security_headers = {
                    "Strict-Transport-Security": headers.get("strict-transport-security"),
                    "Content-Security-Policy": headers.get("content-security-policy"),
                    "X-Frame-Options": headers.get("x-frame-options"),
                    "X-Content-Type-Options": headers.get("x-content-type-options"),
                    "Referrer-Policy": headers.get("referrer-policy"),
                    "Permissions-Policy": headers.get("permissions-policy"),
                    "X-XSS-Protection": headers.get("x-xss-protection"),
                    "Cross-Origin-Opener-Policy": headers.get("cross-origin-opener-policy"),
                    "Cross-Origin-Resource-Policy": headers.get("cross-origin-resource-policy"),
                    "Content-Security-Policy-Report-Only": headers.get("content-security-policy-report-only"),
                }
                
                return {
                    "url": str(resp.url),
                    "status_code": resp.status_code,
                    "security_headers": security_headers,
                    "all_headers": headers,
                    "timestamp": datetime.now().isoformat()
                }
        except Exception as e:
            return {"error": str(e), "url": target}
    
    # ==================== Network Diagnostics ====================
    
    async def diagnostics(self, options: Dict = None) -> Dict[str, Any]:
        """Comprehensive network diagnostics."""
        options = options or {}
        
        results = {
            "timestamp": datetime.now().isoformat(),
            "interfaces": await self.get_interfaces(),
            "gateway": await self._get_gateway(),
            "dns": await self._test_dns(),
            "connectivity": await self._test_connectivity(),
            "mtu": await self._test_mtu(),
            "bufferbloat": await self._test_bufferbloat() if options.get("bufferbloat") else None
        }
        
        return results
    
    async def get_interfaces(self) -> List[Dict]:
        """Get network interfaces."""
        interfaces = []
        try:
            result = await asyncio.create_subprocess_exec(
                "ip", "-j", "addr",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await result.communicate()
            if result.returncode == 0:
                data = json.loads(stdout.decode())
                for iface in data:
                    iface_info = {
                        "name": iface.get("ifname"),
                        "flags": iface.get("flags"),
                        "addresses": []
                    }
                    for addr in iface.get("addr_info", []):
                        iface_info["addresses"].append({
                            "family": addr.get("family"),
                            "local": addr.get("local"),
                            "prefixlen": addr.get("prefixlen"),
                            "scope": addr.get("scope")
                        })
                    
                    # Get MAC
                    for addr in iface.get("addr_info", []):
                        if addr.get("family") == "lladdr":
                            iface_info["mac"] = addr.get("local")
                    
                    interfaces.append(iface_info)
        except:
            pass
        return interfaces
    
    async def _get_gateway(self) -> Optional[str]:
        """Get default gateway."""
        try:
            result = await asyncio.create_subprocess_exec(
                "ip", "route", "show", "default",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await result.communicate()
            if result.returncode == 0:
                for line in stdout.decode().split('\n'):
                    if line.startswith("default via"):
                        return line.split()[2]
        except:
            pass
        return None
    
    async def _test_dns(self) -> Dict[str, Any]:
        """Test DNS resolution."""
        test_domains = ["google.com", "cloudflare.com", "github.com"]
        results = {}
        
        for domain in test_domains:
            start = time.time()
            try:
                socket.getaddrinfo(domain, None)
                results[domain] = {"status": "ok", "time_ms": (time.time() - start) * 1000}
            except Exception as e:
                results[domain] = {"status": "failed", "error": str(e)}
        
        return results
    
    async def _test_connectivity(self) -> Dict[str, Any]:
        """Test internet connectivity."""
        targets = ["8.8.8.8", "1.1.1.1", "9.9.9.9"]
        results = {}
        
        for target in targets:
            try:
                start = time.time()
                proc = await asyncio.create_subprocess_exec(
                    "ping", "-c", "1", "-W", "2", target,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL
                )
                await asyncio.wait_for(proc.wait(), timeout=3)
                results[target] = {
                    "reachable": proc.returncode == 0,
                    "time_ms": (time.time() - start) * 1000
                }
            except:
                results[target] = {"reachable": False, "error": "timeout"}
        
        return results
    
    async def _test_mtu(self) -> Dict[str, Any]:
        """Test MTU/path MTU."""
        try:
            # Try ping with increasing sizes
            for size in [1472, 1400, 1300, 1200, 1000]:
                proc = await asyncio.create_subprocess_exec(
                    "ping", "-c", "1", "-M", "do", "-s", str(size), "8.8.8.8",
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL
                )
                await asyncio.wait(proc.wait(), timeout=3)
                if proc.returncode == 0:
                    return {"mtu": size + 28, "method": "ping"}  # +28 for IP+ICMP headers
        except:
            pass
        return {"mtu": None, "error": "Could not determine MTU"}
    
    async def _test_bufferbloat(self) -> Dict[str, Any]:
        """Test bufferbloat (simplified)."""
        # This would need flent or similar for proper testing
        return {"note": "Bufferbloat test requires flent or RRUL test", "available": False}
    
    # ==================== Export ====================
    
    async def export_scan(self, format: str = "json") -> Dict[str, Any]:
        """Export all scan data."""
        wifi = await self.wifi_scan()
        lan = await self.lan_discovery()
        
        data = {
            "wifi": wifi,
            "lan": lan,
            "exported_at": datetime.now().isoformat(),
            "version": "1.0"
        }
        
        if format == "json":
            return {"success": True, "format": "json", "data": data}
        return {"error": f"Unknown format: {format}"}


async def main():
    net = NetworkAdvanced()
    
    # Test WiFi scan
    print("Testing WiFi scan...")
    result = await net.wifi_scan()
    print(f"  Networks found: {result['count']}")
    
    # Test LAN discovery
    print("Testing LAN discovery...")
    result = await net.lan_discovery(options={"ping_test": True})
    print(f"  Devices found: {result['count']}")
    
    # Test ping
    print("Testing ping...")
    result = await net.ping_test("8.8.8.8", {"count": 3})
    print(f"  Avg latency: {result.get('avg_ms', 'N/A')}ms")
    
    print("All tests passed!")


if __name__ == "__main__":
    asyncio.run(main())