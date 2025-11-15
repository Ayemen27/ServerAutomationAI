"""
Pytest configuration and shared fixtures
"""

import pytest
import tempfile
import shutil
import os
import sys
from pathlib import Path

# Add dev_platform to Python path
sys.path.insert(0, str(Path(__file__).parent.parent))


@pytest.fixture(scope="session")
def temp_dir():
    """Create temporary directory for test session"""
    tmp_dir = tempfile.mkdtemp(prefix="dev_platform_test_")
    yield tmp_dir
    shutil.rmtree(tmp_dir, ignore_errors=True)


@pytest.fixture
def test_db_path(temp_dir):
    """Provide path for test SQLite database"""
    db_path = os.path.join(temp_dir, "test.db")
    yield db_path
    # Cleanup
    if os.path.exists(db_path):
        os.remove(db_path)


@pytest.fixture
def test_cache_path(temp_dir):
    """Provide path for test cache directory"""
    cache_path = os.path.join(temp_dir, "test_cache")
    os.makedirs(cache_path, exist_ok=True)
    yield cache_path
    # Cleanup
    if os.path.exists(cache_path):
        shutil.rmtree(cache_path, ignore_errors=True)


@pytest.fixture
def mock_env_vars(monkeypatch):
    """Set up mock environment variables"""
    test_vars = {
        "GROQ_API_KEY": "test-groq-key-123",
        "GEMINI_API_KEY": "test-gemini-key-456",
        "MISTRAL_API_KEY": "test-mistral-key-789",
        "DATABASE_PATH": ":memory:",
        "CACHE_PATH": "/tmp/test_cache",
        "LOG_LEVEL": "DEBUG"
    }
    
    for key, value in test_vars.items():
        monkeypatch.setenv(key, value)
    
    return test_vars


@pytest.fixture
def sample_user_request():
    """Sample user request for testing"""
    return "Build a simple REST API for managing tasks with CRUD operations"


@pytest.fixture
def sample_plan():
    """Sample valid plan for testing"""
    return {
        "understanding": "Build a REST API for task management with CRUD operations",
        "project_type": "api",
        "technologies": ["Python", "Flask", "SQLite"],
        "tasks": [
            {
                "id": 1,
                "title": "Set up Flask application",
                "description": "Initialize Flask app with basic configuration",
                "dependencies": []
            },
            {
                "id": 2,
                "title": "Create database models",
                "description": "Define SQLite models for tasks",
                "dependencies": [1]
            },
            {
                "id": 3,
                "title": "Implement CRUD endpoints",
                "description": "Create POST, GET, PUT, DELETE endpoints",
                "dependencies": [2]
            }
        ],
        "structure": {
            "files": ["app.py", "models.py", "routes.py", "requirements.txt"],
            "folders": ["tests", "static", "templates"]
        },
        "next_steps": ["Install dependencies", "Initialize database", "Test endpoints"]
    }


@pytest.fixture
def invalid_plan_json():
    """Invalid plan JSON for testing error handling"""
    return '{"understanding": "Test", "tasks": []}'  # Missing required fields


@pytest.fixture
def malformed_json():
    """Malformed JSON for testing parsing errors"""
    return '{"understanding": "Test" "tasks": [invalid}}'
