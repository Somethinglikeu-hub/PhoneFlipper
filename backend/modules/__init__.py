# PhoneFlipper Backend Modules
from .capabilities import CapabilityDetector, Capability
from .network import NetworkScanner
from .bluetooth import BluetoothScanner
from .nfc import NFCScanner
from .infrared import IRScanner
from .usb import USBScanner
from .adb import ADBScanner
from .sensors import SensorScanner
from .qr import QRScanner
from .clipboard import ClipboardManager
from .storage import StorageManager, SavedDevice, ScanHistoryEntry

__all__ = [
    "CapabilityDetector",
    "Capability",
    "NetworkScanner",
    "BluetoothScanner",
    "NFCScanner",
    "IRScanner",
    "USBScanner",
    "ADBScanner",
    "SensorScanner",
    "QRScanner",
    "ClipboardManager",
    "StorageManager",
    "SavedDevice",
    "ScanHistoryEntry",
]