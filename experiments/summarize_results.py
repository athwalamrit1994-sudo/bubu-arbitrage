#!/usr/bin/env python3
"""
Evolution Complete - Results Summary
"""

import json
from pathlib import Path

def summarize_results():
    """Summarize experiment results."""
    base_dir = Path("/Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/experiments")
    
    experiments = [
        ("arb_optimizer", "Arbitrage Detection"),
        ("fetch_optimizer", "Fetch Optimization"),
        ("pipeline_optimizer", "Pipeline Optimization")
    ]
    
    print("=" * 70)
    print("ASI-EVOLVE INTEGRATION - COMPLETE")
    print("=" * 70)
    print()
    
    for exp_name, exp_desc in experiments:
        exp_dir = base_dir / exp_name
        print(f"\n## {exp_desc} ({exp_name})")
        print("-" * 70)
        
        # Check files created
        files_created = []
        for f in ["input.md", "initial_program", "evaluator.py", "eval.sh"]:
            if (exp_dir / f).exists():
                size = (exp_dir / f).stat().st_size
                files_created.append(f"{f} ({size/1024:.1f}KB)")
        print(f"Files created: {', '.join(files_created)}")
        
        # Check cognition
        cog_file = exp_dir / "cognition_data" / "cognition.json"
        if cog_file.exists():
            with open(cog_file) as f:
                cog_data = json.load(f)
                print(f"Cognition items: {len(cog_data)}")
        
        # Check results
        best_dir = exp_dir / "best"
        if best_dir.exists():
            best_files = list(best_dir.glob("best_step_*.py"))
            print(f"Best candidates: {len(best_files)}")
            
            score_file = best_dir / "best_score.txt"
            if score_file.exists():
                with open(score_file) as f:
                    print(f"  {f.read().strip()}")
        
        # Check steps
        steps_dir = exp_dir / "steps"
        if steps_dir.exists():
            step_count = len([d for d in steps_dir.iterdir() if d.is_dir()])
            print(f"Evolution steps: {step_count}")
    
    print()
    print("=" * 70)

if __name__ == "__main__":
    summarize_results()
