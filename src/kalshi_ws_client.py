#!/usr/bin/env python3
"""
Kalshi WebSocket Client with Proper Authentication

Based on Kalshi WebSocket Quick Start guide:
https://docs.kalshi.com/getting_started/quick_start_websockets
"""

import ssl
import socket
import base64
import os
import json
import asyncio
from datetime import datetime
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import load_pem_private_key


class KalshiWebSocketClient:
    """Kalshi WebSocket client with proper authentication."""
    
    def __init__(
        self,
        api_key_id: str,
        private_key_path: str,
        ws_url: str = "wss://api.elections.kalshi.com/trade-api/ws/v2",
        on_message=None,
        on_disconnect=None,
    ):
        self.api_key_id = api_key_id
        self.private_key_path = private_key_path
        self.ws_url = ws_url
        self.on_message = on_message
        self.on_disconnect = on_disconnect
        
        # SSL context
        self.ssl_context = ssl.create_default_context()
        self.ssl_context.check_hostname = False
        self.ssl_context.verify_mode = ssl.CERT_NONE
        
        # Connection state
        self._ws = None
        self._connected = False
        self._running = False
        
        # Load private key
        self._private_key = None
        self._load_private_key()
    
    def _load_private_key(self):
        """Load the private key from file."""
        try:
            with open(self.private_key_path, "rb") as key_file:
                self._private_key = load_pem_private_key(
                    key_file.read(),
                    password=None,  # Change if your key is encrypted
                )
            print(f"Private key loaded from {self.private_key_path}")
        except Exception as e:
            print(f"Failed to load private key: {e}")
            print("This client requires a valid private key for authentication.")
    
    def _create_signature(self, method: str, path: str) -> str:
        """Create PSS signature for the request."""
        timestamp = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.000Z")
        msg_string = f"{method} {path}\nKalshi-Access-Key: {self.api_key_id}\nKalshi-Access-Signature: \nKalshi-Request-Timestamp: {timestamp}\n"
        
        signature = self._private_key.sign(
            msg_string.encode("utf-8"),
            padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32),
            hashes.SHA256(),
        )
        
        return base64.b64encode(signature).decode("utf-8")
    
    def _create_auth_headers(self, method: str, path: str) -> dict:
        """Create authentication headers for WebSocket connection."""
        signature = self._create_signature(method, path)
        timestamp = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.000Z")
        
        return {
            "KALSHI-ACCESS-KEY": self.api_key_id,
            "KALSHI-ACCESS-SIGNATURE": signature,
            "Kalshi-Request-Timestamp": timestamp,
        }
    
    async def connect(self):
        """Connect to Kalshi WebSocket with authentication."""
        if not self._private_key:
            raise RuntimeError("Private key not loaded. Cannot establish authenticated connection.")
        
        # Create auth headers
        path = "/trade-api/ws/v2"
        auth_headers = self._create_auth_headers("GET", path)
        
        # Extract host from URL
        host = "api.elections.kalshi.com"
        
        # Establish SSL connection
        sock = socket.create_connection((host, 443), timeout=10)
        ssock = self.ssl_context.wrap_socket(sock, server_hostname=host)
        
        # WebSocket handshake
        nonce = os.urandom(16)
        key = base64.b64encode(nonce).decode()
        
        handshake = f"GET {path} HTTP/1.1\r\n"
        handshake += f"Host: {host}\r\n"
        handshake += "Upgrade: websocket\r\n"
        handshake += "Connection: Upgrade\r\n"
        handshake += f"Sec-WebSocket-Key: {key}\r\n"
        handshake += "Sec-WebSocket-Version: 13\r\n"
        
        # Add auth headers
        for header, value in auth_headers.items():
            handshake += f"{header}: {value}\r\n"
        
        handshake += "\r\n"
        
        ssock.send(handshake.encode())
        
        # Receive response
        response = b""
        while b"\r\n\r\n" not in response:
            chunk = ssock.recv(4096)
            if not chunk:
                break
            response += chunk
            if len(response) > 10000:
                break
        
        response_str = response.decode("utf-8", errors="ignore")
        
        if "101 Switching" in response_str:
            self._connected = True
            self._ws = ssock
            print("✅ Successfully connected to Kalshi WebSocket!")
            print(f"Response: {response_str.split(chr(10))[0]}")
            return True
        else:
            print(f"❌ Connection failed")
            print(f"Response: {response_str[:200]}")
            ssock.close()
            return False
    
    async def send(self, message: dict):
        """Send JSON message through WebSocket."""
        if not self._connected:
            raise RuntimeError("WebSocket not connected")
        
        msg_json = json.dumps(message)
        msg_bytes = msg_json.encode()
        
        # WebSocket frame: FIN=1, opcode=1 (text)
        frame = bytearray()
        frame.append(0x81)  # FIN + text opcode
        
        payload_len = len(msg_bytes)
        if payload_len < 126:
            frame.append(payload_len)
        else:
            frame.append(126)
            frame.extend(payload_len.to_bytes(2, "big"))
        
        frame.extend(msg_bytes)
        
        self._ws.send(frame)
    
    async def subscribe(self, channels: list, market_tickers: list = None):
        """Subscribe to channels."""
        subscribe_msg = {
            "id": 1,
            "cmd": "subscribe",
            "params": {
                "channels": channels,
            },
        }
        if market_tickers:
            subscribe_msg["params"]["market_tickers"] = market_tickers
        await self.send(subscribe_msg)
    
    async def listen(self):
        """Listen for incoming messages."""
        if not self._connected:
            raise RuntimeError("Not connected")
        
        while self._running:
            try:
                chunk = self._ws.recv(4096)
                if chunk:
                    # Parse WebSocket frame
                    msg_type = chunk[0] & 0x0F
                    if msg_type == 1:  # Text message
                        payload_len = chunk[1] & 0x7F
                        if payload_len < 126:
                            payload_start = 2
                        else:
                            payload_start = 4
                        msg_bytes = chunk[payload_start:]
                        msg = json.loads(msg_bytes.decode())
                        
                        if self.on_message:
                            self.on_message(msg)
            except Exception as e:
                print(f"Error receiving: {e}")
                break
    
    async def start(self):
        """Start the WebSocket client."""
        self._running = True
        await self.connect()
    
    async def stop(self):
        """Stop the WebSocket client."""
        self._running = False
        if self._ws:
            self._ws.close()


async def main():
    """Main function to test the authenticated connection."""
    API_KEY_ID = "01142845-572a-422e-971c-1c80cb11ff63"
    # Note: You need a valid private key file
    PRIVATE_KEY_PATH = "path/to/your/private_key.pem"
    
    client = KalshiWebSocketClient(
        api_key_id=API_KEY_ID,
        private_key_path=PRIVATE_KEY_PATH,
        ws_url="wss://api.elections.kalshi.com/trade-api/ws/v2",
        on_message=lambda msg: print(f"Message: {msg}"),
    )
    
    # Connect
    success = await client.connect()
    if not success:
        print("Connection failed. Make sure you have a valid private key.")
        return
    
    # Subscribe to ticker channel
    await client.subscribe(["ticker"], market_tickers=[])
    
    print("✅ WebSocket connected successfully!")
    print("This client requires a valid private key for authentication.")


if __name__ == "__main__":
    asyncio.run(main())
