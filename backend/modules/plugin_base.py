#!/usr/bin/env python3
"""
Plugin base class for PhoneFlipper modules.
Provides a standardized interface for all feature modules.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class PluginCapability:
    """Capability information for a plugin."""
    module: str
    status: str  # available, permission_required, termux_api_required, root_required, unsupported_hardware
    details: Dict[str, Any] = field(default_factory=dict)
    message: str = ""
    requires_hardware: List[str] = field(default_factory=list)
    requires_root: bool = False
    requires_termux_api: List[str] = field(default_factory=list)


class PluginBase(ABC):
    """Base class for all PhoneFlipper plugins/modules."""
    
    name: str = "base"
    version: str = "1.0.0"
    description: str = "Base plugin"
    requires_hardware: List[str] = []
    requires_root: bool = False
    requires_termux_api: List[str] = []
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.initialized = False
        self.start_time: Optional[datetime] = None
    
    @abstractmethod
    async def initialize(self) -> bool:
        """Initialize the plugin. Return True if successful."""
        pass
    
    @abstractmethod
    async def shutdown(self) -> None:
        """Cleanup resources."""
        pass
    
    @abstractmethod
    async def health_check(self) -> Dict[str, Any]:
        """Return health status."""
        pass
    
    @abstractmethod
    def get_api_routes(self) -> List[Any]:
        """Return FastAPI routes for this plugin."""
        pass
    
    def get_capability_info(self) -> PluginCapability:
        """Return capability information for this plugin."""
        return PluginCapability(
            module=self.name,
            status="available" if self.initialized else "unsupported_hardware",
            details={},
            message=self.description,
            requires_hardware=self.requires_hardware,
            requires_root=self.requires_root,
            requires_termux_api=self.requires_termux_api,
        )
    
    def get_frontend_components(self) -> Dict[str, Any]:
        """Return frontend component definitions (for dynamic loading)."""
        return {}


class PluginRegistry:
    """Registry for managing plugins."""
    
    def __init__(self):
        self.plugins: Dict[str, PluginBase] = {}
        self.routes: List[Any] = []
    
    def register(self, plugin: PluginBase) -> None:
        """Register a plugin."""
        self.plugins[plugin.name] = plugin
    
    def unregister(self, name: str) -> None:
        """Unregister a plugin."""
        if name in self.plugins:
            del self.plugins[name]
    
    def get(self, name: str) -> Optional[PluginBase]:
        """Get a plugin by name."""
        return self.plugins.get(name)
    
    def get_all(self) -> Dict[str, PluginBase]:
        """Get all registered plugins."""
        return self.plugins.copy()
    
    async def initialize_all(self) -> Dict[str, bool]:
        """Initialize all registered plugins."""
        results = {}
        for name, plugin in self.plugins.items():
            try:
                results[name] = await plugin.initialize()
            except Exception as e:
                results[name] = False
        return results
    
    async def shutdown_all(self) -> None:
        """Shutdown all plugins."""
        for plugin in self.plugins.values():
            try:
                await plugin.shutdown()
            except Exception:
                pass
    
    def collect_routes(self) -> List[Any]:
        """Collect all API routes from plugins."""
        routes = []
        for plugin in self.plugins.values():
            if plugin.initialized:
                routes.extend(plugin.get_api_routes())
        return routes
    
    def collect_capabilities(self) -> Dict[str, Any]:
        """Collect capability info from all plugins."""
        return {
            name: plugin.get_capability_info().__dict__
            for name, plugin in self.plugins.items()
        }


# Global registry instance
registry = PluginRegistry()


def register_plugin(plugin: PluginBase) -> None:
    """Convenience function to register a plugin."""
    registry.register(plugin)


def get_plugin(name: str) -> Optional[PluginBase]:
    """Get a plugin from the global registry."""
    return registry.get(name)


def get_all_plugins() -> Dict[str, PluginBase]:
    """Get all plugins from the global registry."""
    return registry.get_all()


async def initialize_all_plugins() -> Dict[str, bool]:
    """Initialize all plugins."""
    return await registry.initialize_all()


async def shutdown_all_plugins() -> None:
    """Shutdown all plugins."""
    await registry.shutdown_all()


def get_all_routes() -> List[Any]:
    """Get all routes from all plugins."""
    return registry.collect_routes()


def get_all_capabilities() -> Dict[str, Any]:
    """Get all capabilities from all plugins."""
    return registry.collect_capabilities()