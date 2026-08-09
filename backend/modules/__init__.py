# PhoneFlipper Backend Modules
from .capabilities import CapabilityDetector, Capability
from .network import NetworkScanner
from .bluetooth import BluetoothScanner
from .nfc import NFCScanner
from .nfc_advanced import NFCAdvanced
from .infrared import IRScanner
from .ir_advanced import IRAdvanced
from .ble_advanced import BLEAdvanced
from .usb import USBScanner
from .usb_advanced import USBAdvanced
from .network_advanced import NetworkAdvanced
from .adb import ADBScanner
from .sensors import SensorScanner
from .qr import QRScanner
from .clipboard import ClipboardManager
from .storage import StorageManager, SavedDevice, ScanHistoryEntry
from .plugin_base import (
    PluginBase,
    PluginCapability,
    PluginRegistry,
    registry,
    register_plugin,
    get_plugin,
    get_all_plugins,
    initialize_all_plugins,
    shutdown_all_plugins,
    get_all_routes,
    get_all_capabilities,
)

__all__ = [
    "CapabilityDetector",
    "Capability",
    "NetworkScanner",
    "NetworkAdvanced",
    "BluetoothScanner",
    "BLEAdvanced",
    "NFCScanner",
    "NFCAdvanced",
    "IRScanner",
    "IRAdvanced",
    "USBScanner",
    "USBAdvanced",
    "ADBScanner",
    "SensorScanner",
    "QRScanner",
    "ClipboardManager",
    "StorageManager",
    "SavedDevice",
    "ScanHistoryEntry",
    "PluginBase",
    "PluginCapability",
    "PluginRegistry",
    "registry",
    "register_plugin",
    "get_plugin",
    "get_all_plugins",
    "initialize_all_plugins",
    "shutdown_all_plugins",
    "get_all_routes",
    "get_all_capabilities",
]