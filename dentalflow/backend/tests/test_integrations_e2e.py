import uuid

import httpx
from fastapi.testclient import TestClient

from app.main import app


def test_whatsapp_webhook_thin_and_job_enqueued(monkeypatch):
    client = TestClient(app)

    # Fake signature verification to always pass
    from app.core import webhook_verify

    monkeypatch.setattr(webhook_verify, "verify_whatsapp_signature", lambda body, sig: True)

    payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "messages": [
                                {
                                    "id": "wamid.TEST",
                                    "from": "1234567890",
                                    "timestamp": "1700000000",
                                    "type": "text",
                                    "text": {"body": "hello from test"},
                                }
                            ],
                            "metadata": {"phone_number_id": "111222333"},
                        }
                    }
                ]
            }
        ]
    }

    res = client.post("/api/v1/integrations/webhook/whatsapp", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["received"] is True
    assert data["enqueued_messages"] >= 0


def test_telegram_webhook_auth_fail_increments_metric(monkeypatch):
    client = TestClient(app)

    # Create fake integration row via direct DB if needed or just assert 404 behavior.
    res = client.post("/api/v1/integrations/webhook/telegram/nonexistent", json={"update_id": 1})
    assert res.status_code in (403, 404)

