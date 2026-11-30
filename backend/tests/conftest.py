import os
from pathlib import Path
import pytest
from sqlalchemy import create_engine, text

# Mandatory dedicated database. Refuse to clear any database without the test name.
url = os.environ.get('TEST_DATABASE_URL', '')
if not url or 'poc_test' not in url.rsplit('/', 1)[-1]:
    raise RuntimeError('Set TEST_DATABASE_URL to a dedicated PostgreSQL database named poc_test')
os.environ['DATABASE_URL'] = url
os.environ['PROVIDER'] = 'fake'
os.environ['ENABLE_FAKE_PROVIDER'] = 'true'
os.environ['APP_INSTANCE'] = 'unit-tests'


@pytest.fixture
def client(tmp_path, monkeypatch):
    from app.config import settings
    from app.db import Session
    from app.api import app
    from fastapi.testclient import TestClient
    cfg = settings()
    monkeypatch.setattr(cfg, 'storage_dir', str(tmp_path))
    with Session.begin() as session:
        session.execute(text('TRUNCATE incidents, evidence, events, chunks, runs, jobs, findings, citations, questions, answers, payment_reviews CASCADE'))
    with TestClient(app) as client:
        yield client


@pytest.fixture
def fixture_path():
    return Path(__file__).parents[1] / 'fixtures'
