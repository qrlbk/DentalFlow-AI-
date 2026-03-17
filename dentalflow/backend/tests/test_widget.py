"""Widget endpoints: init (public, no auth)."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_widget_init_validation_fails_with_empty_body(client: AsyncClient):
    """POST /api/v1/widget/init with missing tenant_slug returns 422."""
    response = await client.post(
        "/api/v1/widget/init",
        json={},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_widget_init_unknown_slug_returns_404_or_400(client: AsyncClient):
    """POST /api/v1/widget/init with unknown slug returns error."""
    response = await client.post(
        "/api/v1/widget/init",
        json={"tenant_slug": "nonexistent-tenant-slug-12345"},
    )
    assert response.status_code in (400, 404)
