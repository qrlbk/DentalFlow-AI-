import pytest
from httpx import AsyncClient

from datetime import datetime, timedelta
from uuid import UUID

from app.core.security import create_access_token, create_refresh_token, get_password_hash
from app.models.analytics import AnalyticsEvent
from app.models.enums import TenantPlan, UserRole
from app.models.tenant import Tenant
from app.models.user import User
from app.models.enums import ConversationStatus
from app.core.database import Base
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.mark.asyncio
async def test_banned_user_cannot_login_or_refresh(client: AsyncClient, db_session: AsyncSession):
    tenant = Tenant(name="T1", slug="t1", plan=TenantPlan.BASIC, is_active=True)
    db_session.add(tenant)
    await db_session.flush()

    banned_user = User(
        tenant_id=tenant.id,
        email="banned@test.com",
        password_hash=get_password_hash("pass1234"),
        role=UserRole.ADMIN,
        branch_id=None,
        is_active=True,
        two_fa_enabled=False,
        ban_until=None,  # banned forever
        ban_reason="test-ban",
    )
    db_session.add(banned_user)
    await db_session.flush()

    r = await client.post(
        "/api/v1/auth/login",
        json={"email": "banned@test.com", "password": "pass1234"},
    )
    assert r.status_code == 401

    refresh_token = create_refresh_token(str(banned_user.id))
    r2 = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert r2.status_code == 401


@pytest.mark.asyncio
async def test_admin_can_ban_unban_deactivate_user(
    client: AsyncClient, db_session: AsyncSession
):
    tenant = Tenant(name="T1", slug="t1a", plan=TenantPlan.BASIC, is_active=True)
    db_session.add(tenant)
    await db_session.flush()

    superadmin = User(
        tenant_id=tenant.id,
        email="superadmin@test.com",
        password_hash=get_password_hash("pass1234"),
        role=UserRole.SUPERADMIN,
        branch_id=None,
        is_active=True,
        two_fa_enabled=False,
    )
    db_session.add(superadmin)
    await db_session.flush()

    target = User(
        tenant_id=tenant.id,
        email="target@test.com",
        password_hash=get_password_hash("pass1234"),
        role=UserRole.ADMIN,
        branch_id=None,
        is_active=True,
        two_fa_enabled=False,
    )
    db_session.add(target)
    await db_session.flush()

    access_token = create_access_token(
        subject=str(superadmin.id),
        tenant_id=str(tenant.id),
        role=superadmin.role.value,
        branch_id=None,
    )
    headers = {"Authorization": f"Bearer {access_token}"}

    # Ban forever via admin endpoint
    r = await client.patch(
        f"/api/v1/admin/users/{target.id}/ban",
        headers=headers,
        json={"ban_until": None, "ban_reason": "spam"},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["ban_reason"] == "spam"
    assert data["ban_until"] is None

    # Login should now be denied
    r_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "target@test.com", "password": "pass1234"},
    )
    assert r_login.status_code == 401

    # Unban
    r2 = await client.patch(
        f"/api/v1/admin/users/{target.id}/unban",
        headers=headers,
    )
    assert r2.status_code == 200
    data2 = r2.json()
    assert data2["ban_reason"] is None
    assert data2["ban_until"] is None

    # Deactivate (soft delete)
    r3 = await client.delete(
        f"/api/v1/admin/users/{target.id}",
        headers=headers,
    )
    assert r3.status_code == 204


@pytest.mark.asyncio
async def test_admin_analytics_dashboard_endpoint(
    client: AsyncClient, db_session: AsyncSession
):
    tenant = Tenant(name="T2", slug="t2", plan=TenantPlan.BASIC, is_active=True)
    db_session.add(tenant)
    await db_session.flush()

    # Create a couple of analytics events to make the endpoint non-trivial.
    db_session.add(AnalyticsEvent(tenant_id=tenant.id, event_type="lead_created"))
    db_session.add(AnalyticsEvent(tenant_id=tenant.id, event_type="appointment_created"))
    db_session.add(AnalyticsEvent(tenant_id=tenant.id, event_type="appointment_confirmed"))
    await db_session.flush()

    from_date = "2000-01-01T00:00:00"
    to_date = "2100-01-01T00:00:00"

    superadmin = User(
        tenant_id=tenant.id,
        email="superadmin2@test.com",
        password_hash=get_password_hash("pass1234"),
        role=UserRole.SUPERADMIN,
        branch_id=None,
        is_active=True,
        two_fa_enabled=False,
    )
    db_session.add(superadmin)
    await db_session.flush()

    access_token = create_access_token(
        subject=str(superadmin.id),
        tenant_id=str(tenant.id),
        role=superadmin.role.value,
        branch_id=None,
    )
    headers = {"Authorization": f"Bearer {access_token}"}

    r = await client.get(
        "/api/v1/admin/analytics/dashboard",
        headers=headers,
        params={"tenant_id": str(tenant.id), "from_date": from_date, "to_date": to_date},
    )
    assert r.status_code == 200
    payload = r.json()
    assert payload["total_leads"] == 1
    assert payload["total_appointments"] == 1

