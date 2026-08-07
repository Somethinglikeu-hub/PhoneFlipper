#!/usr/bin/env python3
"""
Storage management module for PhoneFlipper.
Handles saved devices, scan history, logs, and reports.
"""

import asyncio
import json
import os
import shutil
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict, field
from datetime import datetime


@dataclass
class SavedDevice:
    id: str
    type: str  # network, bluetooth, nfc, usb, adb
    name: str
    data: Dict[str, Any]
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    tags: List[str] = field(default_factory=list)


@dataclass
class ScanHistoryEntry:
    id: str
    module: str
    action: str
    target: Optional[str] = None
    result_summary: str = ""
    success: bool = True
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


class StorageManager:
    """Manages persistent storage for PhoneFlipper."""
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.devices_file = self.data_dir / "devices.json"
        self.history_file = self.data_dir / "history.json"
        self.config_file = self.data_dir / "config.json"
        
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._init_files()
    
    def _init_files(self):
        """Initialize storage files if they don't exist."""
        if not self.devices_file.exists():
            self.devices_file.write_text("[]")
        if not self.history_file.exists():
            self.history_file.write_text("[]")
        if not self.config_file.exists():
            self.config_file.write_text(json.dumps({
                "max_history": 1000,
                "auto_save_devices": True,
                "export_format": "json"
            }, indent=2))
    
    def _load_json(self, file: Path) -> List:
        """Load JSON file."""
        try:
            return json.loads(file.read_text())
        except:
            return []
    
    def _save_json(self, file: Path, data: List):
        """Save JSON file."""
        file.write_text(json.dumps(data, indent=2))
    
    # ==================== DEVICES ====================
    
    def list_devices(self, device_type: Optional[str] = None) -> List[Dict]:
        """List saved devices."""
        devices = self._load_json(self.devices_file)
        if device_type:
            devices = [d for d in devices if d.get("type") == device_type]
        return devices
    
    def get_device(self, device_id: str) -> Optional[Dict]:
        """Get a specific device."""
        devices = self._load_json(self.devices_file)
        for d in devices:
            if d.get("id") == device_id:
                return d
        return None
    
    def save_device(self, device_data: Dict) -> Dict:
        """Save or update a device."""
        devices = self._load_json(self.devices_file)
        
        device_id = device_data.get("id") or f"{device_data.get('type', 'unknown')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        device_data["id"] = device_id
        device_data["updated_at"] = datetime.now().isoformat()
        
        # Check if exists
        existing_idx = None
        for i, d in enumerate(devices):
            if d.get("id") == device_id:
                existing_idx = i
                device_data["created_at"] = d.get("created_at", device_data["updated_at"])
                break
        
        if existing_idx is not None:
            devices[existing_idx] = device_data
        else:
            devices.append(device_data)
        
        self._save_json(self.devices_file, devices)
        return {"success": True, "device_id": device_id, "device": device_data}
    
    def delete_device(self, device_id: str) -> Dict:
        """Delete a saved device."""
        devices = self._load_json(self.devices_file)
        devices = [d for d in devices if d.get("id") != device_id]
        self._save_json(self.devices_file, devices)
        return {"success": True, "device_id": device_id}
    
    # ==================== HISTORY ====================
    
    def add_history(self, entry: Dict) -> Dict:
        """Add a history entry."""
        history = self._load_json(self.history_file)
        
        entry_id = entry.get("id") or f"hist_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
        entry["id"] = entry_id
        entry["timestamp"] = entry.get("timestamp") or datetime.now().isoformat()
        
        history.insert(0, entry)
        
        # Limit history size
        config = self._load_json(self.config_file)
        max_history = config.get("max_history", 1000)
        if len(history) > max_history:
            history = history[:max_history]
        
        self._save_json(self.history_file, history)
        return {"success": True, "entry_id": entry_id}
    
    def get_history(self, limit: int = 100, module: Optional[str] = None) -> List[Dict]:
        """Get scan history."""
        history = self._load_json(self.history_file)
        if module:
            history = [h for h in history if h.get("module") == module]
        return history[:limit]
    
    def clear_history(self) -> Dict:
        """Clear all history."""
        self._save_json(self.history_file, [])
        return {"success": True}
    
    # ==================== EXPORT ====================
    
    def export(self, format_type: str = "json") -> Dict:
        """Export all data as JSON or HTML report."""
        devices = self.list_devices()
        history = self.get_history(limit=1000)
        config = self._load_json(self.config_file)
        
        export_data = {
            "exported_at": datetime.now().isoformat(),
            "version": "1.0.0",
            "devices": devices,
            "history": history,
            "config": config
        }
        
        if format_type == "json":
            return {
                "success": True,
                "format": "json",
                "data": export_data,
                "filename": f"phoneflipper_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            }
        elif format_type == "html":
            html = self._generate_html_report(export_data)
            return {
                "success": True,
                "format": "html",
                "data": html,
                "filename": f"phoneflipper_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
            }
        else:
            return {"error": f"Unknown format: {format_type}"}
    
    def _generate_html_report(self, data: Dict) -> str:
        """Generate HTML report."""
        devices = data.get("devices", [])
        history = data.get("history", [])
        
        html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>PhoneFlipper Report</title>
    <style>
        body {{ font-family: system-ui; max-width: 1200px; margin: 0 auto; padding: 20px; background: #1e1e2e; color: #cdd6f4; }}
        h1 {{ color: #89b4fa; }}
        .section {{ margin: 30px 0; }}
        .device {{ background: #313244; border-radius: 8px; padding: 15px; margin: 10px 0; }}
        .device h3 {{ margin: 0 0 10px 0; color: #f9e2af; }}
        .device .meta {{ color: #a6adc8; font-size: 0.9em; }}
        .history-item {{ background: #313244; border-radius: 8px; padding: 10px; margin: 5px 0; display: flex; justify-content: space-between; }}
        .success {{ border-left: 4px solid #a6e3a1; }}
        .error {{ border-left: 4px solid #f38ba8; }}
        pre {{ background: #1e1e2e; padding: 10px; border-radius: 4px; overflow-x: auto; }}
        .tag {{ background: #45475a; padding: 2px 8px; border-radius: 4px; margin: 2px; display: inline-block; font-size: 0.8em; }}
    </style>
</head>
<body>
    <h1>📱 PhoneFlipper Report</h1>
    <p>Generated: {data['exported_at']}</p>
    <p>Version: {data['version']}</p>
    
    <div class="section">
        <h2>Saved Devices ({len(devices)})</h2>
"""
        
        for device in devices:
            tags = " ".join(f'<span class="tag">{t}</span>' for t in device.get("tags", []))
            html += f"""
        <div class="device">
            <h3>{device.get('name', 'Unknown')}</h3>
            <div class="meta">Type: {device.get('type')} | ID: {device.get('id')} | Created: {device.get('created_at')}</div>
            <div>{tags}</div>
            <pre>{json.dumps(device.get('data', {}), indent=2)}</pre>
        </div>
"""
        
        html += f"""
    </div>
    
    <div class="section">
        <h2>Scan History ({len(history)})</h2>
"""
        
        for entry in history[:200]:
            status_class = "success" if entry.get("success", True) else "error"
            html += f"""
        <div class="history-item {status_class}">
            <div><strong>{entry.get('module', '')}</strong> - {entry.get('action', '')}</div>
            <div>{entry.get('target', '')} | {entry.get('timestamp', '')}</div>
        </div>
"""
        
        html += """
    </div>
</body>
</html>"""
        return html


async def main():
    storage = StorageManager(Path("/root/PhoneFlipper/data"))
    
    # Test save device
    result = storage.save_device({
        "type": "network",
        "name": "Test Router",
        "data": {"ip": "192.168.1.1", "mac": "aa:bb:cc:dd:ee:ff"},
        "tags": ["router", "home"]
    })
    print("Save device:", json.dumps(result, indent=2))
    
    # Test list
    devices = storage.list_devices()
    print("Devices:", json.dumps(devices, indent=2))
    
    # Test history
    storage.add_history({
        "module": "network",
        "action": "scan",
        "target": "192.168.1.0/24",
        "result_summary": "Found 5 devices",
        "success": True
    })
    history = storage.get_history(10)
    print("History:", json.dumps(history, indent=2))
    
    # Test export
    export = storage.export("json")
    print("Export keys:", export.keys())


if __name__ == "__main__":
    asyncio.run(main())