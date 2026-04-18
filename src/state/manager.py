"""
State Management System for Arbitrage Trading v2.0
Implements Hard Gates milestone tracking
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

# State file locations
STATE_DIR = Path(__file__).parent.parent.parent / "state"
CHECKPOINT_DIR = Path(__file__).parent.parent.parent / "checkpoints"
MILESTONE_FILE = STATE_DIR / "v2_milestones.json"


def ensure_directories():
    """Ensure state and checkpoint directories exist."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)


def load_milestone_state() -> Dict[str, Any]:
    """
    Load milestone state from disk.
    
    Returns:
        Dictionary containing all milestone states.
        Returns default structure if file doesn't exist.
    """
    ensure_directories()
    
    if MILESTONE_FILE.exists():
        try:
            with open(MILESTONE_FILE, 'r') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError) as e:
            print(f"Warning: Could not load state file: {e}")
            return get_default_state()
    
    return get_default_state()


def save_milestone_state(state: Dict[str, Any]) -> bool:
    """
    Save milestone state to disk.
    
    Args:
        state: Dictionary containing milestone states
        
    Returns:
        True if saved successfully, False otherwise.
    """
    ensure_directories()
    
    try:
        # Update timestamp
        state['last_updated'] = datetime.utcnow().isoformat() + 'Z'
        
        # Write atomically (tmp file then rename)
        tmp_file = MILESTONE_FILE.with_suffix('.tmp')
        with open(tmp_file, 'w') as f:
            json.dump(state, f, indent=2)
        
        # Atomic rename
        tmp_file.rename(MILESTONE_FILE)
        
        return True
    except IOError as e:
        print(f"Error saving state: {e}")
        return False


def update_milestone(
    milestone_id: str,
    status: str,
    files_modified: Optional[List[str]] = None,
    notes: Optional[str] = None
) -> bool:
    """
    Update a specific milestone's state.
    
    Args:
        milestone_id: ID of milestone (e.g., "M001")
        status: Status (pending|running|complete|failed|blocked)
        files_modified: List of files modified
        notes: Additional notes
        
    Returns:
        True if updated successfully
    """
    state = load_milestone_state()
    
    if 'milestones' not in state:
        state['milestones'] = {}
    
    if milestone_id not in state['milestones']:
        state['milestones'][milestone_id] = {}
    
    milestone = state['milestones'][milestone_id]
    
    # Update fields
    milestone['status'] = status
    milestone['last_updated'] = datetime.utcnow().isoformat() + 'Z'
    
    if files_modified:
        if 'files_modified' not in milestone:
            milestone['files_modified'] = []
        milestone['files_modified'].extend(files_modified)
        milestone['files_modified'] = list(set(milestone['files_modified']))  # Unique
    
    if notes:
        milestone['notes'] = notes
    
    # Set timestamp based on status
    if status == 'running' and 'started_at' not in milestone:
        milestone['started_at'] = datetime.utcnow().isoformat() + 'Z'
    elif status in ['complete', 'failed']:
        milestone['completed_at'] = datetime.utcnow().isoformat() + 'Z'
    
    return save_milestone_state(state)


def write_checkpoint(
    milestone_id: str,
    verdict: str,
    tests: Optional[str] = None,
    files_modified: Optional[List[str]] = None,
    blockers: Optional[List[str]] = None,
    notes: Optional[str] = None
) -> str:
    """
    Write a checkpoint file after milestone completion.
    
    Args:
        milestone_id: ID of milestone
        verdict: PASS or FAIL
        tests: Test results summary (e.g., "4/4 passed")
        files_modified: List of files modified
        blockers: Any unresolved blockers
        notes: Additional notes
        
    Returns:
        Path to checkpoint file
    """
    ensure_directories()
    
    timestamp = datetime.utcnow().strftime('%Y-%m-%d')
    checkpoint_file = CHECKPOINT_DIR / f"{milestone_id}-{timestamp}.checkpoint"
    
    checkpoint = {
        'milestone': milestone_id,
        'completed_at': datetime.utcnow().isoformat() + 'Z',
        'review_verdict': verdict,
        'tests': tests or 'Not run',
        'files_modified': files_modified or [],
        'blockers': blockers or [],
        'notes': notes or '',
        'status': 'complete' if verdict == 'PASS' else 'failed'
    }
    
    with open(checkpoint_file, 'w') as f:
        json.dump(checkpoint, f, indent=2)
    
    return str(checkpoint_file)


def get_default_state() -> Dict[str, Any]:
    """Get default empty state structure."""
    return {
        'project': 'arbitrage-v2.0',
        'version': '2.0.0',
        'milestones': {},
        'last_updated': datetime.utcnow().isoformat() + 'Z'
    }


def get_milestone_status(milestone_id: str) -> Optional[str]:
    """Get status of specific milestone."""
    state = load_milestone_state()
    milestone = state.get('milestones', {}).get(milestone_id, {})
    return milestone.get('status')


def is_blocked(milestone_id: str) -> bool:
    """Check if milestone is blocked."""
    status = get_milestone_status(milestone_id)
    return status == 'blocked'


def can_start(milestone_id: str, dependencies: List[str]) -> bool:
    """
    Check if milestone can start based on dependencies.
    
    Args:
        milestone_id: ID of milestone to check
        dependencies: List of milestone IDs that must be complete
        
    Returns:
        True if all dependencies are complete
    """
    for dep in dependencies:
        status = get_milestone_status(dep)
        if status != 'complete':
            return False
    return True


def list_milestones(filter_status: Optional[str] = None) -> Dict[str, Dict]:
    """List all milestones, optionally filtered by status."""
    state = load_milestone_state()
    milestones = state.get('milestones', {})
    
    if filter_status:
        return {k: v for k, v in milestones.items() 
                if v.get('status') == filter_status}
    
    return milestones


# Initialize on import
if __name__ != '__main__':
    ensure_directories()
