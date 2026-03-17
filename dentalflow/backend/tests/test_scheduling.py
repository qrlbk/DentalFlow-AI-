"""Scheduling endpoints: slots, appointments (auth and validation)."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_slots_requires_auth(client: AsyncClient):
    """GET /api/v1/appointments/slots without auth returns 401."""
    response = await client.get(
        "/api/v1/appointments/slots",
        params={"doctor_id": "00000000-0000-0000-0000-000000000001", "from_date": "2025-01-01T00:00:00", "to_date": "2025-01-02T00:00:00"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_appointment_requires_auth(client: AsyncClient):
    """POST /api/v1/appointments/ without auth returns 401."""
    response = await client.post(
        "/api/v1/appointments/",
        json={
            "client_id": "00000000-0000-0000-0000-000000000001",
            "doctor_id": "00000000-0000-0000-0000-000000000001",
            "branch_id": "00000000-0000-0000-0000-000000000001",
            "service_id": "00000000-0000-0000-0000-000000000001",
            "start_at": "2025-06-01T10:00:00",
        },
    )
    assert response.status_code == 401
