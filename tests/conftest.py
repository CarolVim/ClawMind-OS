"""
pytest fixtures for ClawMind Cognitive TCK
"""
import sys
import os
# Add backend directory to sys.path so we can import 'app'
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../backend'))

import pytest
from app.services.execution_guard import ExecutionGuard
from app.services.execution_guard import ExecutionProofSystem


@pytest.fixture
def eps():
    return ExecutionProofSystem()


@pytest.fixture
def guard(eps):
    g = ExecutionGuard()
    g.eps = eps
    g.capability_validator.eps = eps
    if g.thinking_guard is not None:
        g.thinking_guard.eps = eps
    return g
