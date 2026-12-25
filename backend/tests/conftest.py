import os
import tempfile
from pathlib import Path

import pytest

# Тести не чіпають базу розробника і не ходять до справжньої моделі, навіть якщо є .env:
# load_dotenv не перезаписує вже задані змінні.
os.environ["DATABASE_FILE"] = str(Path(tempfile.mkdtemp()) / "test.db")
os.environ["LLM_API_KEY"] = os.environ["CORS_ORIGINS"] = ""

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402


@pytest.fixture
def client():
    with TestClient(main.app) as c:
        yield c


@pytest.fixture
def session(client):
    return client.post("/start_session", params={"template_code": "nadannya_poslug"}).json()
