"""Unit tests for state manager module."""

import json
import os
import pytest
from datetime import datetime
from pathlib import Path
import tempfile
import shutil

from src.state.manager import (
    load_milestone_state,
    save_milestone_state,
    update_milestone,
    write_checkpoint,
    can_start,
    get_milestone_status,
    get_default_state
)


class TestLoadMilestoneState:
    """Tests for load_milestone_state function."""

    def test_returns_default_state_when_file_missing(self, tmp_path, monkeypatch):
        """Should return default structure when no state file exists."""
        # Set temp directory
        from src.state import manager
        monkeypatch.setattr(manager, 'MILESTONE_FILE', tmp_path / 'nonexistent.json')
        
        state = load_milestone_state()
        
        assert 'project' in state
        assert 'milestones' in state
        assert 'last_updated' in state

    def test_loads_existing_state(self, tmp_path, monkeypatch):
        """Should load existing state file."""
        from src.state import manager
        test_file = tmp_path / 'test_state.json'
        monkeypatch.setattr(manager, 'MILESTONE_FILE', test_file)
        
        # Create test state
        test_state = {
            'project': 'arbitrage-v2.0',
            'milestones': {'M001': {'status': 'complete'}},
            'last_updated': '2026-04-15T10:00:00Z'
        }
        test_file.write_text(json.dumps(test_state))
        
        state = load_milestone_state()
        
        assert state['milestones']['M001']['status'] == 'complete'


class TestSaveMilestoneState:
    """Tests for save_milestone_state function."""

    def test_creates_state_file(self, tmp_path, monkeypatch):
        """Should create state file."""
        from src.state import manager
        test_file = tmp_path / 'test_state.json'
        monkeypatch.setattr(manager, 'MILESTONE_FILE', test_file)
        
        state = get_default_state()
        result = save_milestone_state(state)
        
        assert result is True
        assert test_file.exists()

    def test_updates_timestamp(self, tmp_path, monkeypatch):
        """Should update last_updated timestamp."""
        from src.state import manager
        test_file = tmp_path / 'test_state.json'
        monkeypatch.setattr(manager, 'MILESTONE_FILE', test_file)
        
        before = datetime.utcnow()
        state = get_default_state()
        save_milestone_state(state)
        after = datetime.utcnow()
        
        # Load and verify timestamp was updated
        saved = json.loads(test_file.read_text())
        saved_time = datetime.fromisoformat(saved['last_updated'].replace('Z', '+00:00'))
        assert before.replace(tzinfo=None) <= saved_time.replace(tzinfo=None) <= after.replace(tzinfo=None)


class TestUpdateMilestone:
    """Tests for update_milestone function."""

    def test_creates_new_milestone(self, tmp_path, monkeypatch):
        """Should create new milestone entry."""
        from src.state import manager
        test_file = tmp_path / 'test_state.json'
        monkeypatch.setattr(manager, 'MILESTONE_FILE', test_file)
        
        result = update_milestone('M002', 'running', files_modified=['test.py'])
        
        assert result is True
        state = load_milestone_state()
        assert state['milestones']['M002']['status'] == 'running'

    def test_updates_existing_milestone(self, tmp_path, monkeypatch):
        """Should update existing milestone."""
        from src.state import manager
        test_file = tmp_path / 'test_state.json'
        monkeypatch.setattr(manager, 'MILESTONE_FILE', test_file)
        
        # Create initial
        update_milestone('M001', 'running')
        # Update
        update_milestone('M001', 'complete', notes='Done')
        
        state = load_milestone_state()
        assert state['milestones']['M001']['status'] == 'complete'
        assert state['milestones']['M001']['notes'] == 'Done'


class TestWriteCheckpoint:
    """Tests for write_checkpoint function."""

    def test_creates_checkpoint_file(self, tmp_path, monkeypatch):
        """Should create checkpoint file."""
        from src.state import manager
        monkeypatch.setattr(manager, 'CHECKPOINT_DIR', tmp_path)
        
        checkpoint_path = write_checkpoint(
            milestone_id='M001',
            verdict='PASS',
            tests='3/3',
            files_modified=['test.py']
        )
        
        assert os.path.exists(checkpoint_path)
        
        # Verify content
        with open(checkpoint_path) as f:
            content = json.load(f)
            assert content['milestone'] == 'M001'
            assert content['review_verdict'] == 'PASS'


class TestCanStart:
    """Tests for can_start function."""

    def test_returns_true_when_all_dependencies_complete(self, tmp_path, monkeypatch):
        """Should return True when all dependencies complete."""
        from src.state import manager
        test_file = tmp_path / 'test_state.json'
        monkeypatch.setattr(manager, 'MILESTONE_FILE', test_file)
        
        # Set M001 as complete
        update_milestone('M001', 'complete')
        
        result = can_start('M002', ['M001'])
        
        assert result is True

    def test_returns_false_when_dependency_incomplete(self, tmp_path, monkeypatch):
        """Should return False when dependency not complete."""
        from src.state import manager
        test_file = tmp_path / 'test_state.json'
        monkeypatch.setattr(manager, 'MILESTONE_FILE', test_file)
        
        # Set M001 as running (not complete)
        update_milestone('M001', 'running')
        
        result = can_start('M002', ['M001'])
        
        assert result is False

    def test_returns_true_with_empty_dependencies(self, tmp_path, monkeypatch):
        """Should return True with no dependencies."""
        from src.state import manager
        test_file = tmp_path / 'test_state.json'
        monkeypatch.setattr(manager, 'MILESTONE_FILE', test_file)
        
        result = can_start('M001', [])
        
        assert result is True


class TestGetMilestoneStatus:
    """Tests for get_milestone_status function."""

    def test_returns_status_for_existing_milestone(self, tmp_path, monkeypatch):
        """Should return status for existing milestone."""
        from src.state import manager
        test_file = tmp_path / 'test_state.json'
        monkeypatch.setattr(manager, 'MILESTONE_FILE', test_file)
        
        update_milestone('M001', 'complete')
        
        status = get_milestone_status('M001')
        
        assert status == 'complete'

    def test_returns_none_for_nonexistent_milestone(self, tmp_path, monkeypatch):
        """Should return None for non-existent milestone."""
        from src.state import manager
        test_file = tmp_path / 'test_state.json'
        monkeypatch.setattr(manager, 'MILESTONE_FILE', test_file)
        
        status = get_milestone_status('M999')
        
        assert status is None
