import os
os.environ["DATABASE_URL"]="sqlite:///./tests/nyasi_test.db"

import pytest
from fastapi.testclient import TestClient
from app.db import Base,engine
from app.main import app,attempts

@pytest.fixture(autouse=True)
def clean_database():
    attempts.clear()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield

@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client

def register(client,email="admin@nyasi-test.com",org="Acme"):
    result=client.post("/api/v1/auth/signup",json={"org_name":org,"email":email,"password":"A-strong-password-2026"})
    assert result.status_code==200,result.text
    return result.json()

def headers(token):return {"Authorization":f"Bearer {token}"}
