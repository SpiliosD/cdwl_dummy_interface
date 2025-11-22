"""
Run Manager

Creates immutable run identifiers and supervises start/stop/abort sequences.
"""

import uuid
from datetime import datetime
from typing import Optional, Dict, Any
import logging
import json
import hashlib

logger = logging.getLogger(__name__)


class RunManager:
    """
    Run Manager for creating and managing data acquisition runs.
    
    Responsibilities:
    - Create immutable run identifiers
    - Snapshot config, calibration, scan plan
    - Supervise start/stop/abort sequences
    - Track run metadata
    """
    
    def __init__(self):
        self._current_run: Optional[Dict[str, Any]] = None
        self._run_history: list[Dict[str, Any]] = []
    
    def create_run(
        self,
        scan_plan_id: str,
        description: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Create a new run.
        
        Args:
            scan_plan_id: Scan plan identifier
            description: Run description
            metadata: Additional metadata
            
        Returns:
            Run ID
        """
        run_id = str(uuid.uuid4())
        
        run = {
            "run_id": run_id,
            "scan_plan_id": scan_plan_id,
            "description": description,
            "metadata": metadata or {},
            "status": "CREATED",
            "start_time": None,
            "end_time": None,
            "config_snapshot_id": None,
            "calibration_snapshot_id": None,
            "scan_plan_snapshot_id": None,
        }
        
        self._current_run = run
        logger.info(f"Created run: {run_id}")
        
        return run_id
    
    def start_run(
        self,
        config_snapshot: Dict[str, Any],
        calibration_snapshot: Dict[str, Any],
        scan_plan_snapshot: Dict[str, Any],
    ) -> bool:
        """
        Start the current run.
        
        Args:
            config_snapshot: Configuration snapshot
            calibration_snapshot: Calibration snapshot
            scan_plan_snapshot: Scan plan snapshot
            
        Returns:
            True if successful
        """
        if not self._current_run:
            logger.error("No run to start")
            return False
        
        # Create snapshots
        config_id = self._create_snapshot("config", config_snapshot)
        calibration_id = self._create_snapshot("calibration", calibration_snapshot)
        scan_plan_id = self._create_snapshot("scan_plan", scan_plan_snapshot)
        
        self._current_run["config_snapshot_id"] = config_id
        self._current_run["calibration_snapshot_id"] = calibration_id
        self._current_run["scan_plan_snapshot_id"] = scan_plan_id
        self._current_run["status"] = "RUNNING"
        self._current_run["start_time"] = datetime.now().isoformat()
        
        logger.info(f"Started run: {self._current_run['run_id']}")
        return True
    
    def stop_run(self, status: str = "COMPLETED") -> bool:
        """
        Stop the current run.
        
        Args:
            status: Final run status ("COMPLETED", "ABORTED", "ERROR")
            
        Returns:
            True if successful
        """
        if not self._current_run:
            logger.error("No run to stop")
            return False
        
        self._current_run["status"] = status
        self._current_run["end_time"] = datetime.now().isoformat()
        
        # Move to history
        self._run_history.append(self._current_run.copy())
        run_id = self._current_run["run_id"]
        self._current_run = None
        
        logger.info(f"Stopped run: {run_id} (status: {status})")
        return True
    
    def abort_run(self) -> bool:
        """Abort the current run"""
        return self.stop_run("ABORTED")
    
    def get_current_run(self) -> Optional[Dict[str, Any]]:
        """Get current run information"""
        return self._current_run.copy() if self._current_run else None
    
    def get_run_history(self, limit: int = 100) -> list[Dict[str, Any]]:
        """Get run history"""
        return self._run_history[-limit:]
    
    def _create_snapshot(self, snapshot_type: str, data: Dict[str, Any]) -> str:
        """
        Create a snapshot and return its ID.
        
        Args:
            snapshot_type: Type of snapshot ("config", "calibration", "scan_plan")
            data: Snapshot data
            
        Returns:
            Snapshot ID
        """
        snapshot_id = str(uuid.uuid4())
        json_str = json.dumps(data, sort_keys=True)
        hash_value = hashlib.sha256(json_str.encode()).hexdigest()[:16]
        
        snapshot = {
            "snapshot_id": snapshot_id,
            "type": snapshot_type,
            "data": data,
            "hash": hash_value,
            "created_at": datetime.now().isoformat(),
        }
        
        # In a full implementation, would store in database
        logger.debug(f"Created {snapshot_type} snapshot: {snapshot_id} (hash: {hash_value})")
        
        return snapshot_id

