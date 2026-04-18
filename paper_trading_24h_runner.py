#!/usr/bin/env python3
"""
24-Hour Paper Trading Session Runner
Runs production_trader.py in paper mode for 24 hours with status tracking.
"""

import json
import subprocess
import sys
import time
import signal
from datetime import datetime, timedelta
from pathlib import Path

# Configuration
INTERVAL_SECONDS = 60  # Check every minute
TOTAL_CYCLES = 1440    # 24 hours = 1440 minutes
LOG_FILE = "trading.log"
STATUS_FILE = "paper_trading_status.json"

def save_status(cycle, opportunities_total, trades_simulated, profit_potential, status="running"):
    """Save current session status."""
    data = {
        "timestamp": datetime.now().isoformat(),
        "status": status,
        "cycle": cycle,
        "total_cycles": TOTAL_CYCLES,
        "progress_pct": round((cycle / TOTAL_CYCLES) * 100, 2),
        "opportunities_total": opportunities_total,
        "trades_simulated": trades_simulated,
        "profit_potential": round(profit_potential, 4),
        "time_remaining": str(timedelta(seconds=(TOTAL_CYCLES - cycle) * INTERVAL_SECONDS))
    }
    with open(STATUS_FILE, 'w') as f:
        json.dump(data, f, indent=2)
    return data

def parse_log_for_stats():
    """Parse trading.log for current statistics."""
    opportunities = 0
    trades = 0
    profit = 0.0
    
    try:
        with open(LOG_FILE, 'r') as f:
            lines = f.readlines()
        
        for line in lines:
            if "arbitrage opportunities" in line:
                try:
                    count = int(line.split("Found ")[1].split()[0])
                    opportunities += count
                except:
                    pass
            if "Executed" in line and "trades" in line:
                try:
                    count = int(line.split("Executed ")[1].split()[0])
                    trades += count
                except:
                    pass
            if "Total potential profit" in line:
                try:
                    p = float(line.split(":")[-1].strip())
                    if p > profit:
                        profit = p
                except:
                    pass
    except:
        pass
    
    return opportunities, trades, profit

def print_progress(status):
    """Print formatted progress update."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] Cycle {status['cycle']}/{status['total_cycles']} "
          f"({status['progress_pct']}%) | "
          f"Opp: {status['opportunities_total']} | "
          f"Simulated: {status['trades_simulated']} | "
          f"P&L: ${status['profit_potential']:.4f} | "
          f"Remaining: {status['time_remaining']}")

def run_trading_cycle():
    """Run one trading cycle using production_trader."""
    try:
        result = subprocess.run(
            [sys.executable, "paper_trading_cycle.py"],
            capture_output=True,
            text=True,
            timeout=INTERVAL_SECONDS - 5  # Leave 5s buffer
        )
        return result.returncode == 0
    except subprocess.TimeoutExpired:
        print("Warning: Trading cycle timed out")
        return False
    except Exception as e:
        print(f"Error in trading cycle: {e}")
        return False

def main():
    """Main 24-hour trading loop."""
    print("="*70)
    print("24-HOUR PAPER TRADING SESSION")
    print("="*70)
    print(f"Start: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"End: {(datetime.now() + timedelta(hours=24)).strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Interval: {INTERVAL_SECONDS}s | Total cycles: {TOTAL_CYCLES}")
    print("="*70)
    print()
    
    # Initialize
    opportunities_total = 0
    trades_simulated = 0
    profit_potential = 0.0
    
    # Save initial status
    save_status(0, 0, 0, 0.0, "started")
    
    # Run cycles
    for cycle in range(1, TOTAL_CYCLES + 1):
        # Run trading cycle
        success = run_trading_cycle()
        
        if success:
            # Parse log for updated stats
            opp, trades, profit = parse_log_for_stats()
            opportunities_total = opp
            trades_simulated = trades
            profit_potential = profit
        
        # Save status
        status = save_status(cycle, opportunities_total, trades_simulated, profit_potential)
        
        # Print progress every 10 cycles (10 minutes)
        if cycle % 10 == 0 or cycle == 1:
            print_progress(status)
        
        # Sleep until next cycle
        if cycle < TOTAL_CYCLES:
            time.sleep(INTERVAL_SECONDS)
    
    # Final status
    final_status = save_status(TOTAL_CYCLES, opportunities_total, trades_simulated, 
                               profit_potential, "completed")
    
    print()
    print("="*70)
    print("24-HOUR SESSION COMPLETED")
    print("="*70)
    print(f"Total opportunities found: {opportunities_total}")
    print(f"Total trades simulated: {trades_simulated}")
    print(f"Total P&L: ${profit_potential:.4f}")
    print(f"Session log: {LOG_FILE}")
    print(f"Status file: {STATUS_FILE}")
    print("="*70)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nSession interrupted by user")
        save_status(0, 0, 0, 0.0, "interrupted")
        sys.exit(0)
