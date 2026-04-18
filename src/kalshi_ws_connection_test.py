#!/usr/bin/env python3
"""
Kalshi WebSocket Connection Test
Using message format: timestamp + "GET" + path (no spaces)

The signature format is: {timestamp}GET{path}
Example: "1776175155769GET/trade-api/ws/v2"
"""

import ssl
import socket
import base64
import os
import json
import time
from datetime import datetime, timezone
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.serialization import load_pem_private_key


def create_websocket_connection(
    api_key_id: str,
    private_key_str: str,
    ws_url: str = "wss://api.elections.kalshi.com/trade-api/ws/v2"
):
    """Create a WebSocket connection with proper authentication."""
    
    # Parse URL
    path = "/trade-api/ws/v2"
    host = "api.elections.kalshi.com"
    
    # Load private key
    private_key_str = private_key_str.strip()
    if not private_key_str.startswith("-----BEGIN"):
        private_key_str = f"-----BEGIN PRIVATE KEY-----\n{private_key_str}\n-----END PRIVATE KEY-----"
    private_key = load_pem_private_key(private_key_str.encode(), password=None)
    
    # Create SSL context
    ssl_context = ssl.create_default_context()
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE
    
    # Create socket connection
    sock = socket.create_connection((host, 443), timeout=10)
    ssock = ssl_context.wrap_socket(sock, server_hostname=host)
    
    # Get timestamp in milliseconds
    timestamp_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    
    # Create signature message: timestamp + "GET" + path (no spaces)
    message = f"{timestamp_ms}GET{path}"
    
    # Generate signature using RSA-PSS with SHA256
    signature = private_key.sign(
        message.encode(),
        padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32),
        hashes.SHA256(),
    )
    
    # Base64 encode signature
    signature_b64 = base64.b64encode(signature).decode()
    
    # Create WebSocket handshake request
    nonce = base64.b64encode(os.urandom(16)).decode()
    
    handshake = f"GET {path} HTTP/1.1\r\n"
    handshake += f"Host: {host}\r\n"
    handshake += "Upgrade: websocket\r\n"
    handshake += "Connection: Upgrade\r\n"
    handshake += f"Sec-WebSocket-Key: {nonce}\r\n"
    handshake += "Sec-WebSocket-Version: 13\r\n"
    handshake += f"KALSHI-ACCESS-KEY: {api_key_id}\r\n"
    handshake += f"KALSHI-ACCESS-SIGNATURE: {signature_b64}\r\n"
    handshake += f"KALSHI-ACCESS-TIMESTAMP: {timestamp_ms}\r\n"
    handshake += "\r\n"
    
    # Send handshake
    ssock.send(handshake.encode())
    
    # Receive response
    response = b""
    start = time.time()
    while b"\r\n\r\n" not in response:
        if time.time() - start > 5:
            raise TimeoutError("Handshake response timeout")
        chunk = ssock.recv(4096)
        if not chunk:
            break
        response += chunk
    
    response_str = response.decode("utf-8", errors="ignore")
    status_line = response_str.split("\r\n")[0]
    
    if "101 Switching" in status_line:
        print("✅ WebSocket connection established successfully!")
        print(f"   Server: {host}")
        print(f"   Path: {path}")
        print(f"   Timestamp: {timestamp_ms} ms")
        print(f"   Signature: {signature_b64[:50]}...")
        print()
        
        # Set socket to non-blocking
        ssock.setblocking(False)
        
        # Return socket for further communication
        return ssock, api_key_id, private_key, timestamp_ms
    
    else:
        print(f"❌ Failed to establish WebSocket connection")
        print(f"   Status: {status_line}")
        print()
        ssock.close()
        return None, None, None, None


def send_subscribe_message(ssock, channel: str):
    """Send a subscription message to a WebSocket channel."""
    msg = {
        "type": "subscribe",
        "channel": channel
    }
    message_str = json.dumps(msg) + "\n"
    ssock.send(message_str.encode())
    print(f"Sent subscribe message: {channel}")


def listen_for_messages(ssock, timeout: int = 10):
    """Listen for messages from the WebSocket for a specified timeout."""
    messages = []
    message_buffer = ""
    
    end_time = time.time() + timeout
    
    while time.time() < end_time:
        try:
            chunk = ssock.recv(4096)
            if chunk:
                message_buffer += chunk.decode("utf-8", errors="ignore")
                
                # Process complete messages
                while "\n" in message_buffer:
                    msg_str, message_buffer = message_buffer.split("\n", 1)
                    if msg_str.strip():
                        try:
                            msg = json.loads(msg_str)
                            messages.append(msg)
                            print(f"Received message: {json.dumps(msg, indent=2)[:150]}")
                        except json.JSONDecodeError:
                            print(f"Raw data: {msg_str[:150]}")
            
            time.sleep(0.01)  # Small delay to prevent CPU spinning
            
        except BlockingIOError:
            # No data available, continue waiting
            time.sleep(0.01)
        except ssl.SSLZeroReturnError:
            print("WebSocket connection closed by server")
            break
        except Exception as e:
            print(f"Error receiving: {e}")
            break
    
    return messages


def close_websocket(ssock):
    """Close the WebSocket connection."""
    if ssock:
        try:
            ssock.close()
            print("WebSocket connection closed")
        except Exception as e:
            print(f"Error closing connection: {e}")


# Configuration
API_KEY_ID = "58cf35da-13c8-486a-a610-476191dae1ef"
PRIVATE_KEY_STR = """-----BEGIN RSA PRIVATE KEY-----
MIIEowIBAAKCAQEA4/uTCfWFX7w9iyManI9gr3D0RLtpEL42Q/CQNkwVXFSg9eDY
SPaUw8nSKGKL/nAXwuDl7zl/cg1PNoay4wJTDUqq09PgIftZmjpwjc3WysroEaNe
xIgYTxelQ85wc9kKZIrtFDTzhsLDkvjiVSLv/4sA/OKVgVA3MwsUuUGeQ1M6Z4AL
xZ+nXhVHXNVf0BQTJHr2kz1h1QQmUZmG6jtlbSBrOU86g34sRB16UBicv+TxGNZ1
2d/akRGT3FrkSPhsoHNihoTQsZtKmXKEMfdYVi5R74KUHSnuPjDtiWYDNMgRPCZQ
TKHzW2kk+Onrg7tlYIOsPE+/tQQRvlWmQMjLNwIDAQABAoIBABQyrQbV2X7vOdic
DJCDfcJgh60xmVy7xvaWV01ByMBJJlWCTRPxwwfkvbMiplp6N3CzGH8gOsB+mcT8
taTtBzFtqw+UFtuL3coox63+5yFIs4fuHGHdcm6xBQBD4UYyNWLnXmexS6rMK72K
qHd4d+2agatMSIiQJ11k67oZ+SaBP1U6euVed3ghXAZ7kvpBEKYLQuiCeQzGSlxa
OZJdQF8XjDyl9JrnNcDQyTKAdQIGvGQKQp9gTR+abiPionH0MU3dsgTwAvxWXo++
5AO91QhUoDdGp5fd7umOmY/ozHdfjfrVxvcLCUsao0jAarhzpnDcMhBcjSpIc6c6
es00pWkCgYEA9n29WdVrvnoCsFfDzNlT7BzgGY8L2oznocUJtel2Pgs73eYbTfZU
4n5dZC5B9iBRQS0OPg7w2gHhdVbQqI/jdgxAuFID6APyuNn/I3tFGrJ4SEQ18q2k
ExtBV3wPmMhHx8AljHf/trwQCEnKZhvWyhjnCFqooPC7jmkfkp1HlZ0CgYEA7McN
Or/4Fezl+NQ3UCpBblQbP8EtIUVoJ2soww2bvN7OOkRV83HTBsVdcinXzRxmgtEz
sN+Nxw9w+rJ6enJyXxSQWqMriy6AqazeWAR87WVYsy0XOYslBBD+qzO5iGyor2Mz
C82z3frSaAbixQacwsxAxqK+Tm1n71fMRCuKVeMCgYEA579mtLx81ZQ/TO7nT4UR
a0/mvwEIAw4xhZ4MuDTtD/5d5g4/o7gzLNPkGJmJONA/tQiYeG5xsnbMNBdQjPrj
wAxbGTE7LPvxTCzhvclbOnOLtV40Xps1RSV99LPWsi2zlzGn2/7CtFrys+g03HXW
JyLsrKUYIGDV5lod7injsN0CgYAjfFmROoAV2SFGP5findKclGJZFbyLxfksHzVG
tl1m2wWRWfh/uclktGOi3n6HMQB0DqJumbKH6NqH2APfIhPeCBjyXI4EF/4Ub+IK
0vFeKtg2UkWuzBnKGDnyspfVyGMnlfhqhnO0iwjJqm6GFM2drDrxCib3XhI7nq7w
cI4U/QKBgAhFdBRE86JFIL2QY+X4r/sMCtF+QKW/OpoCBI91dofLakHKuN5bS0d4
I2S0C1s852YLwaBgaHK6FUWOY0VePPNKddYm/Fk5VKlJWkGkKMdqI5S+Cw5aJcXC
Fn+Fo54PiC5YEWeMIcuQnRtPTiu/oKqJVYZwQ57mF5ndgZD31GKx
-----END RSA PRIVATE KEY-----"""

WEBSOCKET_URL = "wss://api.elections.kalshi.com/trade-api/ws/v2"


def main():
    print("╔═══════════════════════════════════════════════════════════════╗")
    print("║  KALSHI WEBSOCKET CONNECTION TEST                             ║")
    print("║  Signature Format: timestamp + 'GET' + path (no spaces)      ║")
    print("╚═══════════════════════════════════════════════════════════════╝")
    print()
    
    print("Config:")
    print(f"  API Key ID: {API_KEY_ID}")
    print(f"  WebSocket URL: {WEBSOCKET_URL}")
    print()
    
    # Connect to WebSocket
    ssock, api_key_id, private_key, timestamp_ms = create_websocket_connection(
        API_KEY_ID,
        PRIVATE_KEY_STR,
        WEBSOCKET_URL
    )
    
    if ssock:
        print()
        print("Subscription test:")
        print("─────────────────────────────────────────────────────────────────")
        
        # Subscribe to public channels (no additional auth required)
        public_channels = ["ticker", "trade", "market_lifecycle_v2"]
        
        for channel in public_channels:
            send_subscribe_message(ssock, channel)
        
        # Listen for messages
        print()
        print("Listening for messages (10 seconds)...")
        print("─────────────────────────────────────────────────────────────────")
        messages = listen_for_messages(ssock, timeout=10)
        
        print()
        print(f"─────────────────────────────────────────────────────────────────")
        print(f"Test complete - Received {len(messages)} messages")
        
        # Close connection
        close_websocket(ssock)
    else:
        print("Failed to establish WebSocket connection")


if __name__ == "__main__":
    main()
