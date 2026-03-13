from app.workers.celery_app import celery_app


@celery_app.task
def aggregate_analytics_events(tenant_id: str, from_date: str, to_date: str):
    # Stub: aggregate analytics_events into materialized view or cache for dashboard
    return {"tenant_id": tenant_id, "aggregated": True}
