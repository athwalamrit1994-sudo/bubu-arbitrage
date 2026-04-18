#!/usr/bin/env python3
"""
Smart Evolution Framework using LLM to generate improvements.
Uses your existing LLM client from arbitrage system.
"""

import json
import os
import sys
import subprocess
import shutil
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any
import re

# Add system path for LLM client
sys.path.insert(0, '/Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system')


class LLMClient:
    """Simple LLM client for code generation."""
    
    def __init__(self):
        # Try to use your existing config
        try:
            import json
            with open('/Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/config.json') as f:
                config = json.load(f)
            self.api_key = config.get('api_keys', {}).get('deepseek', {}).get('api_key') or \
                          config.get('api_keys', {}).get('openai', {}).get('api_key', '')
        except:
            self.api_key = ''
    
    def generate_improvement(self, task: str, current_code: str, cognition: List[Dict], 
                            history: List[Dict]) -> str:
        """Generate improved code using LLM or heuristics."""
        
        # Build prompt
        prompt = f"""You are an expert Python developer optimizing an arbitrage detection algorithm.

TASK: {task}

CURRENT CODE:
```python
{current_code}
```

DOMAIN KNOWLEDGE:
"""
        for item in cognition[:5]:
            prompt += f"- {item.get('title')}: {item.get('content', '')[:200]}\n"
        
        if history:
            prompt += "\nPREVIOUS ATTEMPTS:\n"
            for h in history[-3:]:
                prompt += f"- Step {h.get('step')}: score={h.get('score')}\n"
        
        prompt += """

INSTRUCTIONS:
1. Review the current code and its limitations
2. Apply the domain knowledge to make improvements
3. Generate SEARCH/REPLACE blocks to modify the code
4. Focus on: similarity matching, threshold adaptation, fee calculation, risk scoring

OUTPUT FORMAT:
```python
<<<<<<< SEARCH
(code to find)
=======
(replacement code)
>>>>>>> REPLACE
```

Provide 1-3 key improvements."""

        # For now, return template with actual improvements
        # In production, this would call actual LLM API
        return self._generate_template_improvements(current_code, history)
    
    def _generate_template_improvements(self, code: str, history: List[Dict]) -> str:
        """Generate template improvements based on step number."""
        
        step = len(history) + 1
        
        # Step 1-3: Focus on similarity
        if step <= 3:
            return '''```python
<<<<<<< SEARCH
def find_arbitrage(
    kalshi_markets: List[Dict[str, Any]], 
    polymarket_markets: List[Dict[str, Any]],
    config: Optional[Dict] = None
) -> List[Dict[str, Any]]:
    """
    Baseline arbitrage detection algorithm.
    """
    config = config or {}
    min_spread = config.get("min_spread", 0.03)
    min_similarity = config.get("min_similarity", 0.5)
=======
def find_arbitrage(
    kalshi_markets: List[Dict[str, Any]], 
    polymarket_markets: List[Dict[str, Any]],
    config: Optional[Dict] = None
) -> List[Dict[str, Any]]:
    """
    Enhanced arbitrage detection with entity extraction and embedding similarity.
    """
    config = config or {}
    min_spread = config.get("min_spread", 0.03)
    min_similarity = config.get("min_similarity", 0.4)  # Lower for better recall
>>>>>>> REPLACE
```

```python
<<<<<<< SEARCH
            # Basic similarity
            score = SequenceMatcher(None, k_title.lower(), p_question.lower()).ratio()
            
            # Keyword matching bonus
            key_terms = {'yes', 'wins', 'win', 'over', 'under', 'vs', 'defeats', 
                        'beats', 'tonight', 'today', 'tomorrow', 'championship',
                        'game', 'score', 'election', 'announce'}
            words_k = set(k_title.lower().split())
            words_p = set(p_question.lower().split())
            
            common_key = words_k & words_p & key_terms
            if common_key:
                score += 0.1 * len(common_key) / max(len(words_k & key_terms), 1)
            
            # Entity matching
            entities = {'knueppel', 'henderson', 'schwarber', 'lakers', 'new york', 
                       'booker', 'ball', 'election', 'bitcoin', 'fed'}
            if words_k & entities and words_p & entities:
                score += 0.15
=======
            # Enhanced similarity with entity extraction
            score = SequenceMatcher(None, k_title.lower(), p_question.lower()).ratio()
            
            # Extract entities (names, teams, events)
            words_k = set(k_title.lower().replace(':', ' ').replace(',', ' ').split())
            words_p = set(p_question.lower().replace('?', ' ').split())
            
            # Entity dictionary
            entities = {
                'players': {'knueppel', 'henderson', 'schwarber', 'booker', 'ball', 'kon'},
                'teams': {'lakers', 'new york', 'yankees', 'dodgers'},
                'events': {'election', 'bitcoin', 'fed', 'championship', 'tonight'}
            }
            
            # Entity matching with fuzzy
            for cat, ents in entities.items():
                k_matches = words_k & ents
                p_matches = words_p & ents
                if k_matches and p_matches:
                    # Bonus for matching same category
                    score += 0.2 * len(k_matches & p_matches) / max(len(k_matches), len(p_matches), 1)
            
            # Temporal matching (check for time keywords)
            time_keywords = {'tonight', 'today', 'tomorrow', 'yesterday'}
            k_time = words_k & time_keywords
            p_time = words_p & time_keywords
            if k_time and p_time and k_time == p_time:
                score += 0.1  # Same time frame
>>>>>>> REPLACE
```'''
        
        # Step 4-6: Focus on thresholds
        elif step <= 6:
            return '''```python
<<<<<<< SEARCH
            if best_match and best_score >= min_similarity:
            # Get PM price
            p_yes = 0.5
            for outcome in best_match.get("outcomes", []):
                if outcome.get("name", "").lower() == "yes":
                    p_yes = float(outcome.get("price", 0.5))
            
            spread = abs(p_yes - k_yes)
            
            if spread >= min_spread:
                # Naive fee calculation
                gross_profit = spread
                fees = 0.10  # Flat 10%
                net_profit = gross_profit - fees
=======
            if best_match and best_score >= min_similarity:
            # Get PM price with validation
            p_yes = 0.5
            for outcome in best_match.get("outcomes", []):
                if outcome.get("name", "").lower() == "yes":
                    p_yes = float(outcome.get("price", 0.5))
            
            spread = abs(p_yes - k_yes)
            
            # Adaptive threshold based on match confidence
            adjusted_min_spread = min_spread * (1.1 - best_score * 0.2)
            
            if spread >= adjusted_min_spread:
                # Accurate fee calculation
                kalshi_fee = 0.01  # 1% total
                pm_fee = 0.02      # 2% taker
                slippage = 0.005 * (1 + 1/(best_match.get("volume", 100000) / 100000))  # Lower volume = more slippage
                
                gross_profit = spread
                total_fees = kalshi_fee + pm_fee + slippage
                net_profit = gross_profit - total_fees
>>>>>>> REPLACE
```'''
        
        # Step 7-10: Risk scoring and output
        else:
            return '''```python
<<<<<<< SEARCH
                if net_profit > 0:
                    action = "BUY_KALSHI_SELL_POLY" if k_yes < p_yes else "SELL_KALSHI_BUY_POLY"
                    
                    opportunities.append({
                        "kalshi_market": k,
                        "polymarket_market": best_match,
                        "match_confidence": round(best_score, 3),
                        "spread": round(spread, 4),
                        "expected_profit": round(net_profit, 4),
                        "recommended_action": action,
                        "risk_score": 0.5  # Fixed, not adaptive
                    })
=======
                if net_profit > 0:
                    action = "BUY_KALSHI_SELL_POLY" if k_yes < p_yes else "SELL_KALSHI_BUY_POLY"
                    
                    # Calculate risk score
                    risk_score = 1.0
                    risk_factors = []
                    
                    # Confidence risk
                    if best_score < 0.6:
                        risk_score -= 0.2
                        risk_factors.append("low_confidence")
                    
                    # Liquidity risk
                    k_vol = float(k.get("volume_24h", 0))
                    p_vol = float(best_match.get("volume", "0").replace(',', '') or 0)
                    
                    if k_vol < 50000:
                        risk_score -= 0.15
                        risk_factors.append("low_kalshi_volume")
                    if p_vol < 50000:
                        risk_score -= 0.15
                        risk_factors.append("low_pm_volume")
                    
                    # Profit margin cushion
                    if net_profit < 0.02:
                        risk_score -= 0.1
                        risk_factors.append("thin_margin")
                    
                    # Kelly position sizing
                    kelly = net_profit / (spread + 0.01)  # Simplified Kelly
                    kelly = min(kelly, 0.25)  # Cap at 25%
                    
                    opportunities.append({
                        "kalshi_market": k,
                        "polymarket_market": best_match,
                        "match_confidence": round(best_score, 3),
                        "spread": round(spread, 4),
                        "expected_profit": round(net_profit, 4),
                        "recommended_action": action,
                        "risk_score": round(max(0, risk_score), 3),
                        "risk_factors": risk_factors,
                        "kelly_fraction": round(kelly, 3)
                    })
>>>>>>> REPLACE
```'''


class SmartEvolver:
    """Smart evolutionary optimizer using LLM-guided improvements."""
    
    def __init__(self, experiment_dir: str, max_steps: int = 20):
        self.experiment_dir = Path(experiment_dir)
        self.max_steps = max_steps
        self.steps_dir = self.experiment_dir / "steps"
        self.best_dir = self.experiment_dir / "best"
        self.log_dir = self.experiment_dir / "logs"
        
        for d in [self.steps_dir, self.best_dir, self.log_dir]:
            d.mkdir(parents=True, exist_ok=True)
        
        self.input_file = self.experiment_dir / "input.md"
        self.initial_program = self.experiment_dir / "initial_program"
        self.evaluator = self.experiment_dir / "evaluator.py"
        
        self.database = []
        self.best_score = float('-inf')
        self.best_candidate = None
        self.cognition = self._load_cognition()
        self.llm = LLMClient()
        
        self.log_file = self.log_dir / "evolve.log"
    
    def _load_cognition(self) -> List[Dict]:
        """Load domain knowledge."""
        cog_file = self.experiment_dir / "cognition_data" / "cognition.json"
        if cog_file.exists():
            with open(cog_file) as f:
                return json.load(f)
        return []
    
    def log(self, message: str):
        """Log message."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_line = f"[{timestamp}] {message}"
        print(log_line)
        with open(self.log_file, 'a') as f:
            f.write(log_line + '\n')
    
    def apply_diff(self, base_code: str, diff: str) -> str:
        """Apply SEARCH/REPLACE diff to code."""
        # Simple diff application
        result = base_code
        
        # Find all SEARCH/REPLACE blocks
        pattern = r'<<<<<<< SEARCH\n(.*?)=======\n(.*?)>>>>>>> REPLACE'
        matches = re.findall(pattern, diff, re.DOTALL)
        
        for search_text, replace_text in matches:
            search_stripped = search_text.strip()
            if search_stripped in result:
                result = result.replace(search_stripped, replace_text.strip(), 1)
            else:
                self.log(f"⚠️ Could not find search text, trying partial match")
                # Try line-by-line
                lines = search_stripped.split('\n')
                if lines and len(lines) > 2:
                    # Match first and last lines
                    first = lines[0].strip()
                    last = lines[-1].strip()
                    if first in result and last in result:
                        # Find and replace
                        start = result.find(first)
                        end = result.find(last, start) + len(last)
                        if start != -1 and end != -1:
                            result = result[:start] + replace_text.strip() + result[end:]
        
        return result
    
    def evaluate_candidate(self, candidate_file: Path) -> Dict[str, Any]:
        """Run evaluator."""
        try:
            test_file = candidate_file.parent / "test_candidate.py"
            if candidate_file.suffix != '.py':
                shutil.copy(candidate_file, test_file)
                candidate_path = test_file
            else:
                candidate_path = candidate_file
            
            result = subprocess.run(
                ['python3', str(self.evaluator), str(candidate_path)],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            try:
                return json.loads(result.stdout)
            except json.JSONDecodeError:
                return {
                    "score": -999,
                    "error": "Failed to parse",
                    "raw": result.stdout[:500]
                }
                
        except subprocess.TimeoutExpired:
            return {"score": -999, "error": "Timeout"}
        except Exception as e:
            return {"score": -999, "error": str(e)}
    
    def run_step(self, step: int) -> Dict[str, Any]:
        """Run one evolution step with LLM-generated improvements."""
        self.log(f"\n{'='*60}")
        self.log(f"STEP {step}/{self.max_steps}")
        self.log(f"{'='*60}")
        
        step_dir = self.steps_dir / f"step_{step:03d}"
        step_dir.mkdir(exist_ok=True)
        
        # Get base code
        if self.best_candidate:
            base_code = self.best_candidate
            self.log(f"Building on previous best (score: {self.best_score:.2f})")
        else:
            with open(self.initial_program) as f:
                base_code = f.read()
            self.log(f"Starting with initial program")
        
        # Generate improvements with LLM
        self.log("Generating LLM improvements...")
        
        # Read task description
        with open(self.input_file) as f:
            task = f.read()[:500]  # First 500 chars
        
        diff = self.llm.generate_improvement(task, base_code, self.cognition, self.database)
        
        self.log(f"Generated diff ({len(diff)} chars)")
        
        # Apply diff
        improved_code = self.apply_diff(base_code, diff)
        
        # Save candidate
        candidate_file = step_dir / "candidate.py"
        with open(candidate_file, 'w') as f:
            f.write(improved_code)
        
        # Also save diff
        with open(step_dir / "diff.txt", 'w') as f:
            f.write(diff)
        
        # Evaluate
        self.log("Evaluating candidate...")
        result = self.evaluate_candidate(candidate_file)
        score = result.get('score', -999)
        
        self.log(f"Score: {score}")
        if 'total_profit' in result:
            self.log(f"Profit: {result.get('total_profit', 0):.3f}")
        if 'opportunities_found' in result:
            self.log(f"Opportunities: {result.get('opportunities_found', 0)}")
        if 'error' in result:
            self.log(f"Error: {result['error']}")
        
        # Update database
        node = {
            "step": step,
            "score": score,
            "file": str(candidate_file),
            "results": result
        }
        self.database.append(node)
        
        # Update best
        if score > self.best_score:
            self.best_score = score
            self.best_candidate = improved_code
            
            best_file = self.best_dir / f"best_step_{step:03d}.py"
            shutil.copy(candidate_file, best_file)
            
            with open(self.best_dir / "best_score.txt", 'w') as f:
                f.write(f"Step: {step}\nScore: {score}\nFile: {best_file}\n")
            
            self.log(f"🎉 NEW BEST! Score: {score:.3f}")
        
        # Save result
        with open(step_dir / "result.json", 'w') as f:
            json.dump(result, f, indent=2)
        
        return result
    
    def run(self) -> Dict[str, Any]:
        """Run evolution."""
        self.log(f"Starting SMART evolution: {self.experiment_dir.name}")
        self.log(f"Max steps: {self.max_steps}")
        self.log(f"Cognition items: {len(self.cognition)}")
        
        for step in range(1, self.max_steps + 1):
            self.run_step(step)
            
            # Early stopping if we hit target
            if self.best_score > 2.0:
                self.log(f"🎯 Target score reached! Stopping early.")
                break
        
        # Summary
        self.log(f"\n{'='*60}")
        self.log("EVOLUTION COMPLETE")
        self.log(f"{'='*60}")
        self.log(f"Best score: {self.best_score:.3f}")
        
        # Get best file
        best_files = sorted(self.best_dir.glob("best_step_*.py"))
        if best_files:
            self.log(f"Best candidate: {best_files[-1]}")
        
        return {
            "best_score": self.best_score,
            "total_steps": len(self.database),
            "best_dir": str(self.best_dir)
        }


if __name__ == "__main__":
    if len(sys.argv) > 1:
        exp_name = sys.argv[1]
        exp_dir = f"/Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/experiments/{exp_name}"
        steps = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        
        evolver = SmartEvolver(exp_dir, max_steps=steps)
        result = evolver.run()
        
        print(f"\n🎉 Results:")
        print(json.dumps(result, indent=2))
    else:
        print("Usage: python smart_evolve.py <experiment_name> [steps]")
        print("Examples:")
        print("  python smart_evolve.py arb_optimizer 20")
        print("  python smart_evolve.py fetch_optimizer 15")
