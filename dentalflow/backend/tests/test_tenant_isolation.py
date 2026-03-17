"""Tenant isolation: cross-tenant access should be forbidden."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_protected_route_without_auth_returns_401(client: AsyncClient):
    """GET /api/v1/tenants/ without auth returns 401."""
    response = await client.get("/api/v1/tenants/")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_appointments_list_without_auth_returns_401(client: AsyncClient):
    """GET /api/v1/appointments/ without auth returns 401."""
    response = await client.get("/api/v1/appointments/")
    assert response.status_code == 401
