"""Base scheduler class with round-robin logic"""
import logging
import threading
from typing import List, Dict, Any, Optional
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class BaseScheduler(ABC):
    """Base scheduler with round-robin node selection"""
    
    def __init__(self, provider: str, gpu_nodes: List[Dict[str, Any]]):
        self.provider = provider
        self.gpu_nodes = gpu_nodes
        self.current_index = 0
        self._lock = threading.Lock()
    
    def get_next_node(self) -> Optional[Dict[str, Any]]:
        """Get next node in round-robin rotation"""
        if not self.gpu_nodes:
            return None
        
        with self._lock:
            node = self.gpu_nodes[self.current_index]
            self.current_index = (self.current_index + 1) % len(self.gpu_nodes)
            return node
    
    def find_available_node(self, gpu_client) -> Optional[Dict[str, Any]]:
        """
        Find first available node starting from current round-robin position
        
        Args:
            gpu_client: GPU client instance for status checks
            
        Returns:
            Available node or None if all busy
        """
        if not self.gpu_nodes:
            return None
        
        start_index = self.current_index
        attempts = 0
        
        while attempts < len(self.gpu_nodes):
            node = self.get_next_node()
            status = gpu_client.check_status(node)
            
            if status and not status.get("busy", True):
                logger.debug(f"Found available {self.provider} node: {node.get('node_id')}")
                return node
            
            logger.debug(f"{self.provider} node {node.get('node_id')} is busy")
            attempts += 1
        
        logger.debug(f"All {self.provider} nodes are busy")
        return None
    
    @abstractmethod
    def run(self):
        """Run scheduler loop (implemented by subclasses)"""
        pass

