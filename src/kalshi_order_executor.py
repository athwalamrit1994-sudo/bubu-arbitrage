#!/usr/bin/env python3
"""
Kalshi Order Executor
Places orders on Kalshi markets using authenticated REST API.

Supports:
- Single order placement
- Batch order placement
- Order cancellation
- Portfolio balance check
- Position management
"""

import os
import sys
import json
import time
import ssl
import hashlib
import base64
import hmac
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum
from urllib.request import Request, urlopen
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.backends import default_backend


class OrderType(Enum):
    """Order type enumeration."""
    LIMIT = "limit"
    MARKET = "market"


class OrderSide(Enum):
    """Order side enumeration."""
    BUY = "buy"
    SELL = "sell"


@dataclass
class OrderRequest:
    """Order request data model."""
    ticker: str
    side: OrderSide
    order_type: OrderType
    quantity: int
    price: Optional[float] = None
    client_order_id: Optional[str] = None
    
    def to_dict(self) -> Dict:
        """Convert to API-compatible dictionary."""
        result = {
            "ticker": self.ticker,
            "side": self.side.value,
            "order_type": self.order_type.value,
            "quantity": self.quantity,
        }
        if self.price is not None:
            result["price"] = self.price
        if self.client_order_id:
            result["client_order_id"] = self.client_order_id
        return result


@dataclass
class OrderResponse:
    """Order response data model."""
    order_id: str
    ticker: str
    side: str
    status: str
    quantity: int
    filled: int = 0
    price: Optional[float] = None
    created_at: Optional[str] = None
    client_order_id: Optional[str] = None
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'OrderResponse':
        """Create from API response dictionary."""
        return cls(
            order_id=data.get('order_id', ''),
            ticker=data.get('ticker', ''),
            side=data.get('side', ''),
            status=data.get('status', ''),
            quantity=data.get('quantity', 0),
            filled=data.get('filled', 0),
            price=data.get('price'),
            created_at=data.get('created_at'),
            client_order_id=data.get('client_order_id'),
        )


@dataclass
class PortfolioResponse:
    """Portfolio response data model."""
    balance: float
    total_gain: float
    total_loss: float
    positions: Dict[str, float] = field(default_factory=dict)
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'PortfolioResponse':
        """Create from API response dictionary."""
        return cls(
            balance=data.get('balance', 0),
            total_gain=data.get('total_gain', 0),
            total_loss=data.get('total_loss', 0),
            positions=data.get('positions', {}),
        )


class KalshiOrderExecutor:
    """Executes orders on Kalshi trading API."""
    
    REST_BASE = 'https://api.elections.kalshi.com/trade-api/v2'
    
    # SSL context
    ssl_context = ssl.create_default_context()
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        private_key_path: Optional[str] = None,
        private_key_string: Optional[str] = None,
        config_path: Optional[str] = None,
    ):
        """
        Initialize order executor.
        
        Args:
            api_key: Kalshi API key ID
            private_key_path: Path to RSA private key file
            private_key_string: Private key as string
            config_path: Path to config.json file
        """
        # Load configuration
        self.config = {}
        if config_path and os.path.exists(config_path):
            with open(config_path, 'r') as f:
                self.config = json.load(f)
        
        # Get API key from parameters or config
        self.api_key = api_key or self.config.get('api_keys', {}).get('kalshi', {}).get('api_key', '')
        
        # Get private key from parameters or config
        self.private_key = None
        if private_key_string:
            self.private_key = self._load_private_key_from_string(private_key_string)
        elif private_key_path:
            self.private_key = self._load_private_key_from_file(private_key_path)
        
        # Cache for orders
        self._order_cache: Dict[str, OrderResponse] = {}
        self._last_portfolio_update: Optional[datetime] = None
        self._portfolio_cache: Optional[PortfolioResponse] = None
    
    def _load_private_key_from_string(self, key_string: str) -> rsa.RSAPrivateKey:
        """Load private key from string."""
        key_string = key_string.strip()
        
        # Try PKCS#8 format (PEM)
        if key_string.startswith('-----BEGIN PRIVATE KEY-----'):
            return serialization.load_pem_private_key(
                key_string.encode(),
                password=None,
                backend=default_backend()
            )
        
        # Try PKCS#1 format (PEM)
        if key_string.startswith('-----BEGIN RSA PRIVATE KEY-----'):
            return serialization.load_pem_private_key(
                key_string.encode(),
                password=None,
                backend=default_backend()
            )
        
        raise ValueError("Unable to parse private key string")
    
    def _load_private_key_from_file(self, path: str) -> rsa.RSAPrivateKey:
        """Load private key from file."""
        with open(path, 'r') as f:
            key_string = f.read()
        return self._load_private_key_from_string(key_string)
    
    def _sign_message(self, method: str, path: str) -> Dict[str, str]:
        """
        Create authentication headers for Kalshi API.
        
        Message format: <TIMESTAMP_MS> <HTTP_METHOD> <PATH>
        Example: "1776173491690 GET /trade-api/v2/portfolio/orders"
        
        Returns dict with:
        - KALSHI-ACCESS-KEY
        - KALSHI-ACCESS-SIGNATURE
        - KALSHI-ACCESS-TIMESTAMP
        """
        timestamp = str(int(time.time() * 1000))
        message = f"{timestamp} {method} {path}"
        
        # Sign the message using RSA-PSS with SHA256
        signature = self.private_key.sign(
            message.encode(),
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=hashlib.sha256().digest_size
            ),
            hashes.SHA256()
        )
        
        signature_b64 = base64.b64encode(signature).decode()
        
        return {
            'KALSHI-ACCESS-KEY': self.api_key,
            'KALSHI-ACCESS-SIGNATURE': signature_b64,
            'KALSHI-ACCESS-TIMESTAMP': timestamp,
        }
    
    def _build_request(
        self,
        method: str,
        path: str,
        headers: Optional[Dict[str, str]] = None,
        body: Optional[Dict] = None,
    ) -> Request:
        """Build HTTP request with authentication."""
        auth_headers = self._sign_message(method, path)
        
        if headers is None:
            headers = {}
        headers.update(auth_headers)
        headers['Content-Type'] = 'application/json'
        
        url = f"{self.REST_BASE}{path}"
        req = Request(url, method=method, headers=headers)
        
        if body:
            req.data = json.dumps(body).encode()
        
        return req
    
    def _execute_request(self, request: Request) -> Dict:
        """Execute HTTP request and return response."""
        try:
            with urlopen(request, context=self.ssl_context, timeout=30) as response:
                data = json.loads(response.read().decode())
                return data
        except Exception as e:
            print(f"Request failed: {e}")
            return {'error': str(e)}
    
    def get_portfolio(self) -> PortfolioResponse:
        """Get account portfolio information."""
        path = '/portfolio/balance'
        request = self._build_request('GET', path)
        response = self._execute_request(request)
        
        if 'error' in response:
            print(f"Error fetching portfolio: {response['error']}")
            return PortfolioResponse(balance=0, total_gain=0, total_loss=0)
        
        self._portfolio_cache = PortfolioResponse.from_dict(response)
        self._last_portfolio_update = datetime.now()
        
        return self._portfolio_cache
    
    def get_orders(self, status: Optional[str] = None) -> List[OrderResponse]:
        """Get user orders."""
        path = '/portfolio/orders'
        request = self._build_request('GET', path)
        response = self._execute_request(request)
        
        if 'error' in response:
            print(f"Error fetching orders: {response['error']}")
            return []
        
        orders_data = response.get('orders', [])
        orders = [OrderResponse.from_dict(o) for o in orders_data]
        
        # Cache orders
        for order in orders:
            self._order_cache[order.order_id] = order
        
        return orders
    
    def place_order(self, order: OrderRequest) -> Optional[OrderResponse]:
        """
        Place a single order.
        
        Args:
            order: OrderRequest with order details
            
        Returns:
            OrderResponse with order details, or None if failed
        """
        path = '/portfolio/orders'
        data = {
            'ticker': order.ticker,
            'side': order.side.value,
            'order_type': order.order_type.value,
            'quantity': order.quantity,
        }
        
        if order.price is not None:
            data['price'] = order.price
        
        request = self._build_request('POST', path, body=data)
        response = self._execute_request(request)
        
        if 'error' in response:
            print(f"Error placing order: {response['error']}")
            return None
        
        # Handle both single order and batch response
        if 'order' in response:
            order_data = response['order']
        elif 'orders' in response:
            order_data = response['orders'][0]
        else:
            order_data = response
        
        order_result = OrderResponse.from_dict(order_data)
        self._order_cache[order_result.order_id] = order_result
        
        return order_result
    
    def place_batch_orders(self, orders: List[OrderRequest]) -> List[OrderResponse]:
        """
        Place multiple orders in batch.
        
        Args:
            orders: List of OrderRequest objects
            
        Returns:
            List of OrderResponse objects
        """
        path = '/portfolio/orders/batched'
        data = {
            'orders': [o.to_dict() for o in orders]
        }
        
        request = self._build_request('POST', path, body=data)
        response = self._execute_request(request)
        
        if 'error' in response:
            print(f"Error placing batch orders: {response['error']}")
            return []
        
        orders_data = response.get('orders', [])
        return [OrderResponse.from_dict(o) for o in orders_data]
    
    def cancel_order(self, order_id: str) -> bool:
        """Cancel an order by ID."""
        path = f'/portfolio/orders/{order_id}'
        request = self._build_request('DELETE', path)
        response = self._execute_request(request)
        
        if 'error' in response:
            print(f"Error canceling order: {response['error']}")
            return False
        
        # Remove from cache
        if order_id in self._order_cache:
            del self._order_cache[order_id]
        
        return True
    
    def get_order(self, order_id: str) -> Optional[OrderResponse]:
        """Get order details by ID."""
        path = f'/portfolio/orders/{order_id}'
        request = self._build_request('GET', path)
        response = self._execute_request(request)
        
        if 'error' in response:
            print(f"Error getting order: {response['error']}")
            return None
        
        order = OrderResponse.from_dict(response)
        self._order_cache[order_id] = order
        
        return order
    
    def get_positions(self) -> Dict[str, float]:
        """Get current market positions."""
        portfolio = self.get_portfolio()
        return portfolio.positions
    
    def get_balance(self) -> float:
        """Get account balance."""
        portfolio = self.get_portfolio()
        return portfolio.balance
    
    def execute_arbitrage_order(
        self,
        ticker_a: str,
        ticker_b: str,
        action: str,
        quantity: int = 1,
    ) -> bool:
        """
        Execute arbitrage order: SELL high, BUY low.
        
        Args:
            ticker_a: First market ticker
            ticker_b: Second market ticker
            action: 'SELL_A_BUY_B' or 'SELL_B_BUY_A'
            quantity: Order quantity (default 1)
            
        Returns:
            True if successful, False otherwise
        """
        print(f"[{datetime.now()}] Executing arbitrage order...")
        print(f"  Ticker A: {ticker_a}")
        print(f"  Ticker B: {ticker_b}")
        print(f"  Action: {action}")
        print(f"  Quantity: {quantity}")
        print()
        
        # Get current portfolio balance
        balance = self.get_balance()
        if balance < 10:
            print(f"Error: Insufficient balance: ${balance}")
            return False
        
        # Determine which order to place first
        if action == 'SELL_A_BUY_B':
            # SELL high (A), BUY low (B)
            order_a = OrderRequest(
                ticker=ticker_a,
                side=OrderSide.SELL,
                order_type=OrderType.MARKET,
                quantity=quantity,
            )
            order_b = OrderRequest(
                ticker=ticker_b,
                side=OrderSide.BUY,
                order_type=OrderType.MARKET,
                quantity=quantity,
            )
        else:  # SELL_B_BUY_A
            # SELL high (B), BUY low (A)
            order_a = OrderRequest(
                ticker=ticker_a,
                side=OrderSide.BUY,
                order_type=OrderType.MARKET,
                quantity=quantity,
            )
            order_b = OrderRequest(
                ticker=ticker_b,
                side=OrderSide.SELL,
                order_type=OrderType.MARKET,
                quantity=quantity,
            )
        
        # Execute orders (batch)
        try:
            orders_result = self.place_batch_orders([order_a, order_b])
            
            if orders_result:
                print(f"[SUCCESS] Placed {len(orders_result)} orders:")
                for order in orders_result:
                    print(f"  Order ID: {order.order_id}")
                    print(f"  Ticker: {order.ticker}")
                    print(f"  Side: {order.side}")
                    print(f"  Status: {order.status}")
                    print(f"  Quantity: {order.quantity}")
                    print()
                
                return True
            else:
                print("[FAILED] No orders were placed")
                return False
                
        except Exception as e:
            print(f"[ERROR] Failed to place orders: {e}")
            return False


def main():
    """Main entry point for testing."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Kalshi Order Executor')
    parser.add_argument('--config', default='config.json', help='Config file path')
    parser.add_argument('--api-key', help='API key ID')
    parser.add_argument('--private-key', help='Private key file path')
    parser.add_argument('--ticker-a', required=True, help='First ticker')
    parser.add_argument('--ticker-b', required=True, help='Second ticker')
    parser.add_argument('--action', choices=['SELL_A_BUY_B', 'SELL_B_BUY_A'],
                       required=True, help='Order action')
    parser.add_argument('--quantity', type=int, default=1, help='Order quantity')
    
    args = parser.parse_args()
    
    # Initialize executor
    executor = KalshiOrderExecutor(
        config_path=args.config,
        api_key=args.api_key,
        private_key_path=args.private_key,
    )
    
    # Execute arbitrage order
    success = executor.execute_arbitrage_order(
        ticker_a=args.ticker_a,
        ticker_b=args.ticker_b,
        action=args.action,
        quantity=args.quantity,
    )
    
    if success:
        print("="*60)
        print("ARBITRAGE ORDER EXECUTED SUCCESSFULLY")
        print("="*60)
        
        # Get final balance
        final_balance = executor.get_balance()
        print(f"Final balance: ${final_balance:.2f}")
        
        # Get orders
        orders = executor.get_orders()
        print(f"Total orders: {len(orders)}")
    else:
        print("="*60)
        print("ARBITRAGE ORDER FAILED")
        print("="*60)


if __name__ == '__main__':
    main()
