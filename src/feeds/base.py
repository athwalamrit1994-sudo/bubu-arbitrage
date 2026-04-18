"""Base WebSocket client for real-time market data feeds."""

import asyncio
import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Optional, Set

import websockets
from websockets.exceptions import ConnectionClosed, WebSocketException


class ConnectionState(Enum):
    """WebSocket connection states."""
    DISCONNECTED = auto()
    CONNECTING = auto()
    CONNECTED = auto()
    RECONNECTING = auto()
    ERROR = auto()


@dataclass
class WebSocketConfig:
    """WebSocket client configuration."""
    url: str
    ping_interval: float = 20.0
    ping_timeout: float = 10.0
    reconnect_delay: float = 1.0
    max_reconnect_delay: float = 60.0
    reconnect_backoff: float = 2.0
    max_reconnect_attempts: int = 10
    connection_timeout: float = 10.0
    message_timeout: float = 30.0
    headers: Dict[str, str] = field(default_factory=dict)


@dataclass
class MessageFrame:
    """Standardized message frame from any exchange."""
    timestamp: datetime
    exchange: str
    channel: str
    event_type: str
    data: Dict[str, Any]
    raw_message: Optional[str] = None


class WebSocketClient(ABC):
    """Abstract base class for WebSocket feeds."""
    
    def __init__(self, exchange_name: str, config: WebSocketConfig, logger: Optional[logging.Logger] = None):
        self.exchange_name = exchange_name
        self.config = config
        self.logger = logger or logging.getLogger(self.__class__.__name__)
        
        # Connection state
        self._state = ConnectionState.DISCONNECTED
        self._websocket: Optional[websockets.WebSocketClientProtocol] = None
        self._connection_task: Optional[asyncio.Task] = None
        self._message_task: Optional[asyncio.Task] = None
        self._heartbeat_task: Optional[asyncio.Task] = None
        
        # Reconnection state
        self._reconnect_attempts = 0
        self._current_reconnect_delay = config.reconnect_delay
        
        # Subscriptions
        self._subscribed_channels: Set[str] = set()
        
        # Callbacks
        self._message_handlers: List[Callable[[MessageFrame], None]] = []
        self._error_handlers: List[Callable[[Exception], None]] = []
        self._state_handlers: List[Callable[[ConnectionState], None]] = []
        
        # Message buffer
        self._message_queue: asyncio.Queue[MessageFrame] = asyncio.Queue()
        
        # Stats
        self._messages_received = 0
        self._messages_sent = 0
        self._last_message_time: Optional[datetime] = None
        self._connected_at: Optional[datetime] = None
    
    # --- State Management ---
    
    @property
    def state(self) -> ConnectionState:
        """Current connection state."""
        return self._state
    
    def _set_state(self, new_state: ConnectionState):
        """Set connection state and notify handlers."""
        old_state = self._state
        self._state = new_state
        self.logger.debug(f"State change: {old_state.name} -> {new_state.name}")
        
        for handler in self._state_handlers:
            try:
                handler(new_state)
            except Exception as e:
                self.logger.error(f"State handler error: {e}")
    
    def is_connected(self) -> bool:
        """Check if currently connected."""
        return self._state == ConnectionState.CONNECTED and self._websocket is not None
    
    # --- Event Handlers ---
    
    def on_message(self, handler: Callable[[MessageFrame], None]):
        """Register message handler."""
        self._message_handlers.append(handler)
        return handler
    
    def on_error(self, handler: Callable[[Exception], None]):
        """Register error handler."""
        self._error_handlers.append(handler)
        return handler
    
    def on_state_change(self, handler: Callable[[ConnectionState], None]):
        """Register state change handler."""
        self._state_handlers.append(handler)
        return handler
    
    def _notify_message(self, frame: MessageFrame):
        """Notify all message handlers."""
        for handler in self._message_handlers:
            try:
                handler(frame)
            except Exception as e:
                self.logger.error(f"Message handler error: {e}")
    
    def _notify_error(self, error: Exception):
        """Notify all error handlers."""
        for handler in self._error_handlers:
            try:
                handler(error)
            except Exception:
                pass
    
    # --- Abstract Methods ---
    
    @abstractmethod
    async def _authenticate(self) -> None:
        """Authenticate with the exchange. Override if needed."""
        pass
    
    @abstractmethod
    async def _subscribe(self, channel: str) -> None:
        """Subscribe to a channel."""
        pass
    
    @abstractmethod
    async def _unsubscribe(self, channel: str) -> None:
        """Unsubscribe from a channel."""
        pass
    
    @abstractmethod
    def _parse_message(self, raw_message: str) -> Optional[MessageFrame]:
        """Parse raw message into standardized frame."""
        pass
    
    @abstractmethod
    async def _send_ping(self) -> None:
        """Send heartbeat ping. Override for custom ping format."""
        if self._websocket:
            await self._websocket.ping()
    
    # --- Connection Lifecycle ---
    
    async def connect(self) -> bool:
        """Connect to WebSocket endpoint."""
        if self._state in (ConnectionState.CONNECTED, ConnectionState.CONNECTING):
            self.logger.warning(f"Already {self._state.name.lower()}")
            return False
        
        self._set_state(ConnectionState.CONNECTING)
        
        try:
            self.logger.info(f"Connecting to {self.config.url}")
            
            self._websocket = await asyncio.wait_for(
                websockets.connect(
                    self.config.url,
                    extra_headers=self.config.headers,
                    ping_interval=None,  # We handle pings manually
                    ping_timeout=None
                ),
                timeout=self.config.connection_timeout
            )
            
            self._set_state(ConnectionState.CONNECTED)
            self._connected_at = datetime.utcnow()
            self._reconnect_attempts = 0
            self._current_reconnect_delay = self.config.reconnect_delay
            
            # Authenticate if needed
            await self._authenticate()
            
            # Resubscribe to previous channels
            for channel in self._subscribed_channels:
                await self._subscribe(channel)
            
            # Start background tasks
            self._message_task = asyncio.create_task(self._message_loop())
            self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())
            
            self.logger.info("Connected successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Connection failed: {e}")
            self._set_state(ConnectionState.ERROR)
            self._notify_error(e)
            return False
    
    async def disconnect(self) -> None:
        """Disconnect from WebSocket."""
        if self._state == ConnectionState.DISCONNECTED:
            return
        
        self.logger.info("Disconnecting...")
        self._set_state(ConnectionState.DISCONNECTED)
        
        # Cancel background tasks
        if self._heartbeat_task:
            self._heartbeat_task.cancel()
            try:
                await self._heartbeat_task
            except asyncio.CancelledError:
                pass
        
        if self._message_task:
            self._message_task.cancel()
            try:
                await self._message_task
            except asyncio.CancelledError:
                pass
        
        # Close websocket
        if self._websocket:
            try:
                await self._websocket.close()
            except Exception as e:
                self.logger.warning(f"Error closing websocket: {e}")
            finally:
                self._websocket = None
        
        self.logger.info("Disconnected")
    
    async def _message_loop(self) -> None:
        """Main message receiving loop."""
        if not self._websocket:
            return
        
        try:
            async for message in self._websocket:
                self._messages_received += 1
                self._last_message_time = datetime.utcnow()
                
                # Parse message
                frame = self._parse_message(message)
                if frame:
                    self._notify_message(frame)
                    
        except ConnectionClosed as e:
            self.logger.warning(f"Connection closed: {e}")
            await self._handle_disconnect()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            self.logger.error(f"Message loop error: {e}")
            await self._handle_disconnect()
    
    async def _heartbeat_loop(self) -> None:
        """Send periodic heartbeats."""
        try:
            while self._state == ConnectionState.CONNECTED:
                await asyncio.sleep(self.config.ping_interval)
                
                if self._websocket and self._state == ConnectionState.CONNECTED:
                    try:
                        await asyncio.wait_for(
                            self._send_ping(),
                            timeout=self.config.ping_timeout
                        )
                    except Exception as e:
                        self.logger.warning(f"Heartbeat failed: {e}")
                        await self._handle_disconnect()
                        
        except asyncio.CancelledError:
            raise
    
    async def _handle_disconnect(self) -> None:
        """Handle unexpected disconnection."""
        if self._state == ConnectionState.RECONNECTING:
            return
        
        self._set_state(ConnectionState.RECONNECTING)
        
        # Cancel current tasks
        for task in [self._message_task, self._heartbeat_task]:
            if task:
                task.cancel()
        
        # Attempt reconnection
        while self._reconnect_attempts < self.config.max_reconnect_attempts:
            if self._state == ConnectionState.DISCONNECTED:
                break  # User initiated disconnect
            
            self._reconnect_attempts += 1
            self.logger.info(
                f"Reconnecting ({self._reconnect_attempts}/{self.config.max_reconnect_attempts}) "
                f"in {self._current_reconnect_delay}s..."
            )
            
            await asyncio.sleep(self._current_reconnect_delay)
            
            # Exponential backoff
            self._current_reconnect_delay = min(
                self._current_reconnect_delay * self.config.reconnect_backoff,
                self.config.max_reconnect_delay
            )
            
            if await self.connect():
                return
        
        self.logger.error("Max reconnection attempts reached")
        self._set_state(ConnectionState.ERROR)
    
    # --- Public API ---
    
    async def subscribe(self, channel: str) -> bool:
        """Subscribe to a channel."""
        if channel not in self._subscribed_channels:
            self._subscribed_channels.add(channel)
        
        if self.is_connected():
            try:
                await self._subscribe(channel)
                return True
            except Exception as e:
                self.logger.error(f"Subscribe error: {e}")
                return False
        return True  # Will subscribe on connect
    
    async def unsubscribe(self, channel: str) -> bool:
        """Unsubscribe from a channel."""
        self._subscribed_channels.discard(channel)
        
        if self.is_connected():
            try:
                await self._unsubscribe(channel)
                return True
            except Exception as e:
                self.logger.error(f"Unsubscribe error: {e}")
                return False
        return True
    
    async def send(self, message: Dict[str, Any]) -> bool:
        """Send message to WebSocket."""
        if not self.is_connected():
            self.logger.warning("Not connected, cannot send message")
            return False
        
        try:
            await self._websocket.send(json.dumps(message))
            self._messages_sent += 1
            return True
        except Exception as e:
            self.logger.error(f"Send error: {e}")
            return False
    
    def get_stats(self) -> Dict[str, Any]:
        """Get connection statistics."""
        return {
            "exchange": self.exchange_name,
            "state": self._state.name,
            "connected_at": self._connected_at.isoformat() if self._connected_at else None,
            "last_message_time": self._last_message_time.isoformat() if self._last_message_time else None,
            "messages_received": self._messages_received,
            "messages_sent": self._messages_sent,
            "subscribed_channels": list(self._subscribed_channels),
            "reconnect_attempts": self._reconnect_attempts
        }
