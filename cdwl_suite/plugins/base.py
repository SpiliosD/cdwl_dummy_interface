"""
Base plugin interface
"""

from abc import ABC, abstractmethod
from typing import Any, Dict
import hashlib
import json


class BasePlugin(ABC):
    """
    Base class for all plugins.
    
    Common plugin API:
    - init
    - process
    - accumulate
    - compute_result
    - reset
    - get_version_hash
    """
    
    def __init__(self, name: str, parameters: Dict[str, Any]):
        self.name = name
        self.parameters = parameters
        self._initialized = False
    
    @abstractmethod
    def init(self) -> bool:
        """Initialize plugin"""
        pass
    
    @abstractmethod
    def process(self, data: Any) -> Any:
        """Process data"""
        pass
    
    def accumulate(self, data: Any):
        """Accumulate data for batch processing"""
        pass
    
    def compute_result(self) -> Any:
        """Compute final result from accumulated data"""
        pass
    
    def reset(self):
        """Reset plugin state"""
        pass
    
    def get_version_hash(self) -> str:
        """Get version hash for provenance"""
        params_str = json.dumps(self.parameters, sort_keys=True)
        return hashlib.sha256(f"{self.__class__.__name__}:{params_str}".encode()).hexdigest()[:16]

