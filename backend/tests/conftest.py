import os
import tempfile
from pathlib import Path

# Configure BEFORE the app is imported.
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["DATA_PATH"] = str(Path(__file__).parent / "sample.csv")
os.environ["LLM_MODE"] = "mock"

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:  # runs lifespan: creates tables and imports sample.csv
        yield c
