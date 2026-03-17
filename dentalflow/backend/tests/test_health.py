"""Health endpoint tests. No DB/Redis required for structure check."""
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_health_returns_status():
    """GET /health returns 200 or 503 and body has status and app."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get("/health")
    assert response.status_code in (200, 503)
    data = response.json()
    assert "status" in data
    assert "app" in data
    if response.status_code == 200:
        assert data.get("db") == "ok"
        assert data.get("redis") == "ok"
