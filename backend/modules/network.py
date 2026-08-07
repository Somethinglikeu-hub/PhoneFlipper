#!/usr/bin/env python3
"""
Network scanning module for PhoneFlipper.
Wi-Fi/LAN device discovery, port scanning, DNS, TLS, HTTP headers.
"""

import asyncio
import ipaddress
import json
import socket
import ssl
import subprocess
import time
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime

import httpx


@dataclass
class NetworkDevice:
    ip: str
    mac: Optional[str] = None
    hostname: Optional[str] = None
    vendor: Optional[str] = None
    ports: List[int] = None
    last_seen: str = None


class NetworkScanner:
    """Network scanning and inspection utilities."""
    
    def __init__(self):
        self.timeout = 5
        self.max_concurrent = 50
    
    async def scan_network(self, target: Optional[str] = None, options: Dict = None) -> Dict[str, Any]:
        """Scan local network for devices."""
        options = options or {}
        
        # Determine network range
        if target:
            network = target
        else:
            network = await self._get_local_network()
        
        if not network:
            return {"error": "Could not determine local network", "devices": []}
        
        # Parse CIDR
        try:
            net = ipaddress.ip_network(network, strict=False)
        except ValueError:
            return {"error": f"Invalid network: {network}", "devices": []}
        
        # Limit scan size - default to smaller range for speed
        max_hosts = options.get("max_hosts", 64)
        hosts = list(net.hosts())[:max_hosts]
        
        # Overall timeout for entire scan
        scan_timeout = options.get("scan_timeout", 15)
        
        # Try Termux:API WiFi scan first
        wifi_devices = await self._wifi_scan()
        
        # Ping sweep with overall timeout
        try:
            devices = await asyncio.wait_for(
                self._ping_sweep(hosts, options.get("ping_timeout", 1)),
                timeout=scan_timeout
            )
        except asyncio.TimeoutError:
            return {"error": f"Scan timeout after {scan_timeout}s", "devices": [], "partial": True}
        
        # Enrich with ARP/mac info
        for device in devices:
            mac = await self._get_mac(device.ip)
            if mac:
                device.mac = mac
                device.vendor = await self._mac_vendor(mac)
        
        # Merge with WiFi scan results
        for wdev in wifi_devices:
            if not any(d.ip == wdev.get("ip") for d in devices):
                devices.append(NetworkDevice(**wdev))
        
        return {
            "network": str(net),
            "scanned_hosts": len(hosts),
            "found_devices": len(devices),
            "devices": [asdict(d) for d in devices],
            "wifi_scan": wifi_devices,
            "timestamp": datetime.now().isoformat()
        }
    
    async def _get_local_network(self) -> Optional[str]:
        """Get local network CIDR."""
        try:
            # Try ip command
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
                        src_ip = route["prefsrc"]
                        # Guess /24
                        return f"{src_ip}/24"
        except:
            pass
        
        # Fallback: get from socket
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            return f"{local_ip}/24"
        except:
            pass
        
        return None
    
    async def _wifi_scan(self) -> List[Dict]:
        """Scan WiFi using Termux:API."""
        devices = []
        try:
            proc = await asyncio.create_subprocess_exec(
                "termux-wifi-scaninfo",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=10)
            if proc.returncode == 0:
                data = json.loads(stdout.decode())
                for ap in data:
                    devices.append({
                        "ip": ap.get("ip", ""),
                        "mac": ap.get("bssid", ""),
                        "hostname": ap.get("ssid", ""),
                        "vendor": f"WiFi AP (ch:{ap.get('frequency', '?')})",
                        "signal": ap.get("level", 0)
                    })
        except:
            pass
        return devices
    
    async def _ping_sweep(self, hosts: List[ipaddress.IPv4Address], timeout: float) -> List[NetworkDevice]:
        """Ping sweep hosts."""
        devices = []
        semaphore = asyncio.Semaphore(self.max_concurrent)
        
        async def ping_host(host):
            async with semaphore:
                try:
                    proc = await asyncio.create_subprocess_exec(
                        "ping", "-c", "1", "-W", str(int(timeout * 1000)), str(host),
                        stdout=asyncio.subprocess.DEVNULL,
                        stderr=asyncio.subprocess.DEVNULL
                    )
                    await asyncio.wait_for(proc.wait(), timeout=timeout + 1)
                    if proc.returncode == 0:
                        return NetworkDevice(ip=str(host), last_seen=datetime.now().isoformat())
                except:
                    pass
            return None
        
        tasks = [ping_host(h) for h in hosts]
        results = await asyncio.gather(*tasks)
        devices = [r for r in results if r]
        return devices
    
    async def _get_mac(self, ip: str) -> Optional[str]:
        """Get MAC address from ARP table."""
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
    
    async def _mac_vendor(self, mac: str) -> Optional[str]:
        """Look up MAC vendor (OUI)."""
        # Simple local OUI lookup - in production would use a database
        oui = mac[:8].upper().replace(":", "-")
        common_ouis = {
            "00-1A-2B": "Intel",
            "00-1B-2C": "Apple",
            "00-1C-2D": "Samsung",
            "00-1D-2E": "Huawei",
            "00-1E-2F": "Xiaomi",
            "DC-A6-32": "Raspberry Pi",
            "B8-27-EB": "Raspberry Pi",
        }
        return common_ouis.get(oui, "Unknown")
    
    async def port_scan(self, target: str, options: Dict = None) -> Dict[str, Any]:
        """Safe TCP port scan."""
        options = options or {}
        ports = options.get("ports", [21, 22, 23, 25, 53, 80, 110, 139, 143, 443, 445, 993, 995, 1723, 3306, 3389, 5432, 5900, 8080, 8443])
        timeout = options.get("timeout", 2)
        
        # Validate target - only allow localhost/private IPs for safety
        if not self._is_safe_target(target):
            return {"error": "Target not allowed for safety", "open_ports": []}
        
        open_ports = []
        semaphore = asyncio.Semaphore(100)
        
        async def scan_port(port):
            async with semaphore:
                try:
                    reader, writer = await asyncio.wait_for(
                        asyncio.open_connection(target, port),
                        timeout=timeout
                    )
                    writer.close()
                    await writer.wait_closed()
                    return port
                except:
                    pass
            return None
        
        tasks = [scan_port(p) for p in ports]
        results = await asyncio.gather(*tasks)
        open_ports = [r for r in results if r]
        
        return {
            "target": target,
            "scanned_ports": len(ports),
            "open_ports": open_ports,
            "timestamp": datetime.now().isoformat()
        }
    
    def _is_safe_target(self, target: str) -> bool:
        """Check if target is safe to scan (localhost/private)."""
        try:
            ip = ipaddress.ip_address(target)
            return ip.is_loopback or ip.is_private
        except ValueError:
            # Try to resolve hostname
            try:
                ips = socket.getaddrinfo(target, None)
                for ip_info in ips:
                    ip = ipaddress.ip_address(ip_info[4][0])
                    if not (ip.is_loopback or ip.is_private):
                        return False
                return True
            except:
                return False
    
    async def dns_lookup(self, target: str, options: Dict = None) -> Dict[str, Any]:
        """DNS lookup."""
        options = options or {}
        record_types = options.get("types", ["A", "AAAA", "MX", "TXT", "NS", "CNAME"])
        
        results = {}
        for rtype in record_types:
            try:
                if rtype in ["A", "AAAA"]:
                    info = socket.getaddrinfo(target, None, socket.AF_INET if rtype == "A" else socket.AF_INET6)
                    results[rtype] = [i[4][0] for i in info]
                else:
                    # Use dig for other types
                    proc = await asyncio.create_subprocess_exec(
                        "dig", "+short", rtype, target,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE
                    )
                    stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=5)
                    if proc.returncode == 0:
                        results[rtype] = stdout.decode().strip().split("\n")
            except:
                results[rtype] = []
        
        return {
            "domain": target,
            "records": results,
            "timestamp": datetime.now().isoformat()
        }
    
    async def tls_info(self, target: str, options: Dict = None) -> Dict[str, Any]:
        """Get TLS certificate info."""
        options = options or {}
        port = options.get("port", 443)
        
        if not self._is_safe_target(target):
            return {"error": "Target not allowed for safety"}
        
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
        
        # Ensure URL format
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


async def main():
    scanner = NetworkScanner()
    
    # Test network scan
    print("=== Network Scan ===")
    result = await scanner.scan_network()
    print(json.dumps(result, indent=2)[:2000])
    
    # Test port scan
    print("\n=== Port Scan (localhost) ===")
    result = await scanner.port_scan("127.0.0.1")
    print(json.dumps(result, indent=2))
    
    # Test DNS
    print("\n=== DNS Lookup ===")
    result = await scanner.dns_lookup("google.com")
    print(json.dumps(result, indent=2))
    
    # Test TLS
    print("\n=== TLS Info ===")
    result = await scanner.tls_info("google.com")
    print(json.dumps(result, indent=2)[:2000])
    
    # Test HTTP headers
    print("\n=== HTTP Headers ===")
    result = await scanner.http_headers("https://google.com")
    print(json.dumps(result, indent=2)[:2000])


if __name__ == "__main__":
    asyncio.run(main())