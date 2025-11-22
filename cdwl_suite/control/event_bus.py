"""
Event Bus

Publishes state, alarm, scan, and run events.
Implemented with gRPC streaming (or optional ZeroMQ).
"""

from enum import Enum
from typing import List, Callable, Optional, Dict
from datetime import datetime
import uuid
import logging

logger = logging.getLogger(__name__)


class EventType(Enum):
    """Event types"""
    STATE_CHANGE = "STATE_CHANGE"
    ALARM = "ALARM"
    SCAN = "SCAN"
    RUN = "RUN"
    FAULT = "FAULT"
    DIAGNOSTIC = "DIAGNOSTIC"


class Severity(Enum):
    """Event severity"""
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class Event:
    """Event object"""
    
    def __init__(
        self,
        event_type: EventType,
        component: str,
        message: str,
        severity: Severity = Severity.INFO,
        metadata: Optional[dict] = None,
    ):
        self.event_id = str(uuid.uuid4())
        self.type = event_type
        self.timestamp = datetime.now()
        self.component = component
        self.message = message
        self.severity = severity
        self.metadata = metadata or {}


class EventBus:
    """
    Event bus for publishing and subscribing to events.
    
    In a full implementation, would use gRPC streaming or ZeroMQ.
    For now, uses in-process callbacks.
    """
    
    def __init__(self):
        self._subscribers: Dict[EventType, List[Callable[[Event], None]]] = {}
        self._event_history: List[Event] = []
        self._max_history = 1000
    
    def publish(self, event: Event):
        """Publish an event"""
        # Add to history
        self._event_history.append(event)
        if len(self._event_history) > self._max_history:
            self._event_history.pop(0)
        
        # Notify subscribers
        subscribers = self._subscribers.get(event.type, [])
        for callback in subscribers:
            try:
                callback(event)
            except Exception as e:
                logger.error(f"Event callback error: {e}")
        
        # Also notify "all events" subscribers
        all_subscribers = self._subscribers.get(None, [])
        for callback in all_subscribers:
            try:
                callback(event)
            except Exception as e:
                logger.error(f"Event callback error: {e}")
    
    def subscribe(self, event_type: Optional[EventType], callback: Callable[[Event], None]):
        """
        Subscribe to events.
        
        Args:
            event_type: Event type to subscribe to (None for all events)
            callback: Callback function
        """
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        self._subscribers[event_type].append(callback)
    
    def unsubscribe(self, event_type: Optional[EventType], callback: Callable[[Event], None]):
        """Unsubscribe from events"""
        if event_type in self._subscribers:
            if callback in self._subscribers[event_type]:
                self._subscribers[event_type].remove(callback)
    
    def get_event_history(
        self,
        event_type: Optional[EventType] = None,
        limit: int = 100,
    ) -> List[Event]:
        """Get event history"""
        events = self._event_history
        if event_type:
            events = [e for e in events if e.type == event_type]
        return events[-limit:]

