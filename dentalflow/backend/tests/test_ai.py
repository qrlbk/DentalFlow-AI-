"""AI endpoints: classify (validation and schema)."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_classify_validation_fails_with_empty_body(client: AsyncClient):
    """POST /api/v1/ai/classify with invalid body returns 422."""
    response = await client.post(
        "/api/v1/ai/classify",
        json={},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_classify_requires_auth(client: AsyncClient):
    """POST /api/v1/ai/classify without auth returns 401."""
    response = await client.post(
        "/api/v1/ai/classify",
        json={"text": "Хочу записаться к врачу"},
    )
    assert response.status_code == 401
