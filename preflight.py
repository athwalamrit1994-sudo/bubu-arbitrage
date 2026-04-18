#!/usr/bin/env python3
"""
M001: Standalone Preflight Check Module
No dependencies on src/ to avoid circular imports.
"""

import json
import sys
import urllib.request
import urllib.error
import ssl
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum


class CheckStatus(Enum):
    """Status of a preflight check."""
    PASS = "pass"
    FAIL = "fail"
    WARN = "warn"
    SKIP = "skip"


@dataclass
class PreflightResult:
    """Result of a preflight check."""
    name: str
    status: CheckStatus
    message: str
    details: Optional[Dict] = None


class PreflightChecker:
    """Validates trading system before execution."""
    
    def __init__(self, config: Dict):
        self.config = config
        self.results: List[PreflightResult] = []
        
    def run_all_checks(self) -> Tuple[bool, List[PreflightResult]]:
        """Run all preflight checks."""
        self.results = []
        
        # Core checks (must pass)
        self.results.append(self._check_config_valid())
        self.results.append(self._check_api_credentials())
        
        # Network checks (may be skipped in restricted env)
        self.results.append(self._check_kalshi_connectivity())
        self.results.append(self._check_polymarket_connectivity())
        
        # Determine if safe to proceed
        critical_fails = [
            r for r in self.results 
            if r.status == CheckStatus.FAIL and 
            r.name in ['config_valid', 'api_credentials']
        ]
        
        all_passed = len(critical_fails) == 0
        
        return all_passed, self.results
    
    def _check_config_valid(self) -> PreflightResult:
        """Validate configuration structure."""
        try:
            if not self.config:
                return PreflightResult(
                    'config_valid',
                    CheckStatus.FAIL,
                    'Configuration is empty or failed to load'
                )
            
            # Check required sections
            required_sections = ['api_keys', 'circuit_breaker', 'profit_threshold']
            missing = [s for s in required_sections if s not in self.config]
            
            if missing:
                return PreflightResult(
                    'config_valid',
                    CheckStatus.FAIL,
                    f'Missing config sections: {missing}'
                )
            
            # Check API key structure
            api_keys = self.config.get('api_keys', {})
            kalshi = api_keys.get('kalshi', {})
            polymarket = api_keys.get('polymarket', {})
            
            kalshi_ok = bool(kalshi.get('api_key'))
            poly_ok = bool(
                polymarket.get('api_key') and 
                polymarket.get('api_secret')
            )
            
            return PreflightResult(
                'config_valid',
                CheckStatus.PASS,
                f'Config valid. Kalshi: {"✓" if kalshi_ok else "✗"}, '
                f'Polymarket: {"✓" if poly_ok else "✗"}',
                {'kalshi_configured': kalshi_ok, 'polymarket_configured': poly_ok}
            )
            
        except Exception as e:
            return PreflightResult(
                'config_valid',
                CheckStatus.FAIL,
                f'Configuration check error: {e}'
            )
    
    def _check_api_credentials(self) -> PreflightResult:
        """Check API credentials are present."""
        api_keys = self.config.get('api_keys', {})
        
        kalshi = api_keys.get('kalshi', {})
        polymarket = api_keys.get('polymarket', {})
        
        issues = []
        
        # Check Kalshi
        kalshi_key = kalshi.get('api_key', '')
        if not kalshi_key:
            issues.append('Kalshi API key missing')
        elif len(kalshi_key) < 20:
            issues.append('Kalshi API key appears invalid (too short)')
        
        # Check Polymarket
        poly_key = polymarket.get('api_key', '')
        poly_secret = polymarket.get('api_secret', '')
        
        if not poly_key:
            issues.append('Polymarket API key missing')
        if not poly_secret:
            issues.append('Polymarket API secret missing')
        
        if issues:
            return PreflightResult(
                'api_credentials',
                CheckStatus.FAIL,
                f'Credential issues: {"; ".join(issues)}'
            )
        
        return PreflightResult(
            'api_credentials',
            CheckStatus.PASS,
            'API credentials configured for both exchanges',
            {
                'kalshi_key_present': True,
                'polymarket_key_present': True,
                'polymarket_secret_present': True
            }
        )
    
    def _check_kalshi_connectivity(self) -> PreflightResult:
        """Test Kalshi API connectivity."""
        try:
            url = "https://demo-api.kalshi.com/v1/markets?limit=1"
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, context=ctx, timeout=10) as resp:
                if resp.status == 200:
                    return PreflightResult(
                        'kalshi_connectivity',
                        CheckStatus.PASS,
                        'Kalshi API reachable (demo endpoint)'
                    )
                else:
                    return PreflightResult(
                        'kalshi_connectivity',
                        CheckStatus.WARN,
                        f'Kalshi API returned status {resp.status}'
                    )
                    
        except urllib.error.URLError as e:
            if 'nodename' in str(e).lower() or 'getaddrinfo' in str(e).lower():
                return PreflightResult(
                    'kalshi_connectivity',
                    CheckStatus.SKIP,
                    'Network unavailable (expected in restricted environment)'
                )
            return PreflightResult(
                'kalshi_connectivity',
                CheckStatus.WARN,
                f'Kalshi connectivity issue: {e}'
            )
        except Exception as e:
            return PreflightResult(
                'kalshi_connectivity',
                CheckStatus.WARN,
                f'Kalshi check error: {e}'
            )
    
    def _check_polymarket_connectivity(self) -> PreflightResult:
        """Test Polymarket API connectivity."""
        try:
            url = "https://gamma-api.polymarket.com/markets?limit=1"
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, context=ctx, timeout=10) as resp:
                if resp.status == 200:
                    return PreflightResult(
                        'polymarket_connectivity',
                        CheckStatus.PASS,
                        'Polymarket API reachable'
                    )
                else:
                    return PreflightResult(
                        'polymarket_connectivity',
                        CheckStatus.WARN,
                        f'Polymarket API returned status {resp.status}'
                    )
                    
        except urllib.error.URLError as e:
            if 'nodename' in str(e).lower() or 'getaddrinfo' in str(e).lower():
                return PreflightResult(
                    'polymarket_connectivity',
                    CheckStatus.SKIP,
                    'Network unavailable (expected in restricted environment)'
                )
            return PreflightResult(
                'polymarket_connectivity',
                CheckStatus.WARN,
                f'Polymarket connectivity issue: {e}'
            )
        except Exception as e:
            return PreflightResult(
                'polymarket_connectivity',
                CheckStatus.WARN,
                f'Polymarket check error: {e}'
            )
    
    def print_report(self):
        """Print formatted preflight report."""
        print("\n" + "="*70)
        print("PREFLIGHT CHECK REPORT (M001)")
        print("="*70)
        
        for result in self.results:
            icon = {
                CheckStatus.PASS: "✅",
                CheckStatus.FAIL: "❌",
                CheckStatus.WARN: "⚠️",
                CheckStatus.SKIP: "⏭️"
            }.get(result.status, "?")
            
            print(f"{icon} {result.name:30s} [{result.status.value:6s}] {result.message}")
        
        print("="*70)
        
        # Summary
        passed = sum(1 for r in self.results if r.status == CheckStatus.PASS)
        failed = sum(1 for r in self.results if r.status == CheckStatus.FAIL)
        warnings = sum(1 for r in self.results if r.status == CheckStatus.WARN)
        skipped = sum(1 for r in self.results if r.status == CheckStatus.SKIP)
        
        print(f"\nSummary: {passed} passed, {failed} failed, {warnings} warnings, {skipped} skipped")
        
        if failed == 0:
            print("Status: ✅ READY FOR TRADING")
        else:
            print(f"Status: ❌ {failed} CRITICAL ISSUES - FIX BEFORE TRADING")
        
        print("="*70 + "\n")


def run_preflight_checks(config_path: str = "config.json") -> bool:
    """Run preflight checks and return if safe to proceed."""
    try:
        with open(config_path) as f:
            config = json.load(f)
    except Exception as e:
        print(f"❌ Failed to load config: {e}")
        return False
    
    checker = PreflightChecker(config)
    all_passed, results = checker.run_all_checks()
    checker.print_report()
    
    return all_passed


def preflight_check_for_trader(config: Dict) -> bool:
    """Integration function for production_trader.py."""
    checker = PreflightChecker(config)
    all_passed, results = checker.run_all_checks()
    
    # Log results (using print for standalone module)
    for result in results:
        status_str = result.status.value.upper()
        print(f"[Preflight] {result.name}: [{status_str}] {result.message}")
    
    passed = sum(1 for r in results if r.status == CheckStatus.PASS)
    failed = sum(1 for r in results if r.status == CheckStatus.FAIL)
    print(f"Preflight complete: {passed} passed, {failed} failed")
    
    return all_passed


if __name__ == "__main__":
    success = run_preflight_checks(sys.argv[1] if len(sys.argv) > 1 else "config.json")
    sys.exit(0 if success else 1)
