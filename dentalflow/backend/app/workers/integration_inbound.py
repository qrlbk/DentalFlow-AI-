import asyncio
import uuid
from datetime import datetime, timedelta, timezone
import re
from typing import Any

from sqlalchemy import select

from app.core.pubsub import inbox_channel, publish
from app.core.database import apply_rls_tenant, async_session_factory
from app.models.client import Client
from app.core.retry_policy import compute_backoff_with_jitter, is_retryable_exception
from app.models.conversation import Conversation
from app.models.enums import ConversationStatus, MessageSenderType, BookingOfferedBy
from app.models.integration_job import IntegrationJob
from app.modules.conversation.service import create_message
from app.schemas.conversation import MessageCreate
from app.modules.booking_session.service import get_active_booking_session
from app.modules.booking_flow.service import (
    create_appointment_from_booking_session,
    get_recent_chat_messages,
    offer_slots_and_save_context,
    parse_slot_confirmation,
)
from app.modules.integration.dlq_service import create_dead_letter_job
from app.modules.integration.job_service import (
    set_integration_job_dead_lettered,
    set_integration_job_done,
    set_integration_job_failed,
    set_integration_job_processing,
)
from app.modules.integration.whatsapp import WAInboundMessage, WAStatusUpdate
from app.modules.integration.telegram import TelegramInboundMessage
from app.modules.integration import service as integration_service
from app.modules.ai.pipeline import run_inbound_pipeline
from app.modules.ai.context import build_ai_context
from app.modules.ai.service import widget_agent_reply, record_ai_run
from app.modules.ai_mutations.service import handle_ai_mutation_flow
from app.workers.async_runner import run_async_task
from app.workers.celery_app import celery_app
from app.core.config import settings
from app.workers.messaging import send_telegram_message, send_whatsapp_message, send_whatsapp_web_message


def _run_async(coro):
    return run_async_task(coro)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _telegram_followup_from_pipeline(pipeline_result: dict | None) -> str:
    """Text for the post-AI Telegram message (after the quick ACK from inbound)."""
    suggested_raw = (pipeline_result or {}).get("suggested_response")
    suggested = (suggested_raw or "").strip() if suggested_raw else ""
    escalated = bool((pipeline_result or {}).get("escalated"))
    if suggested and not escalated:
        return suggested
    if not escalated:
        return "Спасибо! Сообщение получено. Скоро отвечу подробнее."
    if suggested:
        return suggested
    return (
        "Ваше обращение передано оператору. "
        "Мы свяжемся с вами в ближайшее время."
    )


def _fmt_slot_dt(dt: datetime | None) -> str:
    return dt.strftime("%d.%m.%Y %H:%M") if dt else ""


def _looks_like_new_date_request(text: str) -> bool:
    t = (text or "").strip().lower()
    if not t:
        return False
    if any(k in t for k in ("сегодня", "завтра", "послезавтра")):
        return True
    if re.search(r"\d{1,2}:\d{2}", t):
        return True
    if re.search(r"\d{1,2}\.\d{1,2}(?:\.\d{4})?", t):
        return True
    return any(k in t for k in ("апрел", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек", "январ", "фев", "март"))


async def _persist_ai_reply_for_inbox(
    db,
    tenant_id: uuid.UUID,
    conv: Conversation,
    body: str,
) -> None:
    await create_message(
        db,
        tenant_id=tenant_id,
        conversation_id=conv.id,
        data=MessageCreate(text=body),
        sender_type=MessageSenderType.AI,
        sender_id=None,
    )
    publish(
        inbox_channel(str(tenant_id)),
        {"type": "new_message", "conversation_id": str(conv.id), "client_id": str(conv.client_id)},
    )


async def _build_messenger_reply_with_mode(
    db,
    tenant_uuid: uuid.UUID,
    conv: Conversation,
    message_text: str,
    source_message_id: uuid.UUID | None,
) -> tuple[str, bool]:
    """
    Full AI path for Telegram and WhatsApp: classify, booking flow, widget_agent_reply.
    Other channels get classification + short follow-up only.
    Returns (ai_response, escalated).
    """
    channel = (conv.channel or "").strip().lower()
    if channel not in ("telegram", "whatsapp"):
        pipeline_result = await run_inbound_pipeline(db, tenant_uuid, conv, message_text)
        escalated = bool((pipeline_result or {}).get("escalated"))
        if escalated:
            conv.status = ConversationStatus.ESCALATED
            await db.flush()
        return _telegram_followup_from_pipeline(pipeline_result), escalated

    integ = await integration_service.get_integration_by_provider(db, tenant_uuid, channel)
    mode, memory_turns, _confirm_mode, mutation_policy = integration_service.telegram_ai_settings_from_config(
        integ.config if integ else {}
    )

    pipeline_result = await run_inbound_pipeline(db, tenant_uuid, conv, message_text)
    intent = str((pipeline_result or {}).get("intent") or "")
    confidence = float((pipeline_result or {}).get("confidence") or 0.0)
    suggested = str((pipeline_result or {}).get("suggested_response") or "").strip()
    escalated = bool((pipeline_result or {}).get("escalated"))

    if escalated:
        conv.status = ConversationStatus.ESCALATED
        await db.flush()

    tenant_context = await build_ai_context(db, tenant_uuid, include_catalog=True, include_kb=True, kb_limit=10)
    chat_messages = await get_recent_chat_messages(db, conv.id, memory_turns=memory_turns)
    turn_instruction: str | None = None
    booking_source = "telegram" if channel == "telegram" else "whatsapp"

    active_session = await get_active_booking_session(db, conv.id, tenant_uuid)
    if not (active_session and active_session.slots):
        mut_reply, mut_handled = await handle_ai_mutation_flow(
            db,
            tenant_uuid,
            conv,
            conv.client_id,
            message_text,
            mutation_policy,
            intent,
            confidence,
            channel,
            source_message_id,
        )
        if mut_handled:
            await record_ai_run(
                db,
                tenant_id=tenant_uuid,
                conversation_id=conv.id,
                task_type="mutation_flow",
                input_payload={"text": message_text, "intent": intent},
                output_payload={"handled": True},
                confidence_score=confidence,
                escalated_to_human=False,
                latency_ms=None,
            )
            return mut_reply, escalated

    if active_session and active_session.slots:
        slot_index = parse_slot_confirmation(message_text, len(active_session.slots))
        if slot_index is not None:
            idempotency_key = f"{channel}:{conv.id}:{source_message_id or uuid.uuid4()}"
            created, booked_start_at = await create_appointment_from_booking_session(
                db,
                tenant_uuid,
                conv.client_id,
                idempotency_key,
                active_session,
                slot_index,
                source=booking_source,
            )
            if created:
                conv.status = ConversationStatus.SCHEDULED
                await db.flush()
                return (
                    f"Готово! Записал(а) вас на {_fmt_slot_dt(booked_start_at)}. "
                    "Если хотите, могу сразу подобрать другое время.",
                    escalated,
                )
            # Requested slot became unavailable -> immediately refresh offers from current availability.
            refreshed_reply, _slots = await offer_slots_and_save_context(
                db,
                conv,
                tenant_uuid,
                conv.client_id,
                preferred_text=None,
                source_message_id=source_message_id,
                offered_by=BookingOfferedBy.AI,
            )
            return (
                "К сожалению, этот слот уже заняли. " + (
                    refreshed_reply or "Выберите, пожалуйста, другой доступный слот."
                ),
                escalated,
            )
        else:
            if _looks_like_new_date_request(message_text):
                refreshed_reply, _slots = await offer_slots_and_save_context(
                    db,
                    conv,
                    tenant_uuid,
                    conv.client_id,
                    preferred_text=message_text,
                    source_message_id=source_message_id,
                    offered_by=BookingOfferedBy.AI,
                )
                return (
                    refreshed_reply or "Проверил(а) доступность. Выберите, пожалуйста, подходящий слот по номеру.",
                    escalated,
                )
            turn_instruction = (
                f"Клиент должен выбрать слот по номеру (1–{len(active_session.slots)}) "
                "или написать «подтверждаю» для первого. Напомни это одним коротким сообщением."
            )
    elif intent == "booking_request" and confidence >= 0.7:
        reply_text, slots = await offer_slots_and_save_context(
            db,
            conv,
            tenant_uuid,
            conv.client_id,
            preferred_text=message_text,
            source_message_id=source_message_id,
            offered_by=BookingOfferedBy.AI,
        )
        if slots:
            # Slot list must remain deterministic to avoid hallucinated dates/times.
            return reply_text, escalated
        else:
            turn_instruction = reply_text or "Ответь по контексту: запись сейчас недоступна или нужна доп. информация."
    elif mode == "classifier_memory" and suggested and confidence >= 0.7:
        turn_instruction = (
            f"Продолжи диалог естественно. Уместный ответ в духе: «{suggested[:200]}». "
            "Можешь перефразировать своими словами."
        )
    else:
        turn_instruction = "Продолжи диалог естественно, не теряй контекст и помоги довести клиента до записи."

    ai_response = await widget_agent_reply(
        chat_messages,
        turn_instruction=turn_instruction,
        tenant_knowledge=tenant_context or None,
    )
    if not ai_response:
        ai_response = _telegram_followup_from_pipeline(pipeline_result)
    return ai_response, escalated


@celery_app.task(bind=True, max_retries=3)
def run_inbound_ai_pipeline_job(
    self,
    integration_job_id: str,
    tenant_id: str,
    conversation_id: str,
    message_text: str,
):
    """
    Heavy AI pipeline for a single inbound message.

    Updates `integration_jobs` state:
    - done on success
    - failed/dead_lettered on terminal error
    """

    job_uuid = uuid.UUID(integration_job_id)
    tenant_uuid = uuid.UUID(tenant_id)
    conv_uuid = uuid.UUID(conversation_id)

    async def _runner() -> None:
        async with async_session_factory() as db:
            await apply_rls_tenant(db, tenant_uuid)
            job = await db.get(IntegrationJob, job_uuid)
            if not job:
                # Nothing to update; still try the pipeline to avoid message loss.
                conv = (
                    await db.execute(
                        select(Conversation).where(
                            Conversation.id == conv_uuid,
                            Conversation.tenant_id == tenant_uuid,
                        )
                    )
                ).scalar_one_or_none()
                if conv:
                    body, _escalated = await _build_messenger_reply_with_mode(
                        db, tenant_uuid, conv, message_text, source_message_id=None
                    )
                    if conv.channel == "telegram":
                        client = await db.get(Client, conv.client_id)
                        chat_id = (client.phone or "").strip() if client else ""
                        if chat_id:
                            await _persist_ai_reply_for_inbox(db, tenant_uuid, conv, body)
                            send_telegram_message.apply_async(
                                args=[
                                    chat_id,
                                    body,
                                    str(tenant_uuid),
                                ],
                                queue="outbound_sending",
                            )
                    elif conv.channel == "whatsapp":
                        client = await db.get(Client, conv.client_id)
                        phone = (client.phone or "").strip() if client else ""
                        if phone:
                            await _persist_ai_reply_for_inbox(db, tenant_uuid, conv, body)
                            if (settings.whatsapp_web_bridge_url or "").strip():
                                send_whatsapp_web_message.apply_async(
                                    args=[phone, body, str(tenant_uuid)],
                                    queue="outbound_sending",
                                )
                            else:
                                send_whatsapp_message.apply_async(
                                    args=[phone, body, str(tenant_uuid)],
                                    queue="outbound_sending",
                                )
                    await db.commit()
                return

            await set_integration_job_processing(db, job_uuid)
            await db.commit()

            try:
                # Smoke-test triggers:
                # - __SMOKE_RETRY__ makes this task fail with a retryable exception
                # - __SMOKE_HEAVY_SLEEP__ blocks the heavy worker to test queue isolation
                if message_text == "__SMOKE_RETRY__":
                    raise ConnectionError("smoke_retry_simulated")
                if message_text == "__SMOKE_HEAVY_SLEEP__":
                    await asyncio.sleep(15)

                conv = (
                    await db.execute(
                        select(Conversation).where(
                            Conversation.id == conv_uuid,
                            Conversation.tenant_id == tenant_uuid,
                        )
                    )
                ).scalar_one_or_none()
                if not conv:
                    raise ValueError("conversation_not_found")

                body, _escalated = await _build_messenger_reply_with_mode(
                    db, tenant_uuid, conv, message_text, source_message_id=None
                )
                # Second Telegram message after AI (first ACK is sent in process_telegram_inbound_job).
                if conv.channel == "telegram":
                    client = await db.get(Client, conv.client_id)
                    chat_id = (client.phone or "").strip() if client else ""
                    if chat_id:
                        await _persist_ai_reply_for_inbox(db, tenant_uuid, conv, body)
                        send_telegram_message.apply_async(
                            args=[
                                chat_id,
                                body,
                                str(tenant_uuid),
                            ],
                            queue="outbound_sending",
                        )
                elif conv.channel == "whatsapp":
                    client = await db.get(Client, conv.client_id)
                    phone = (client.phone or "").strip() if client else ""
                    if phone:
                        await _persist_ai_reply_for_inbox(db, tenant_uuid, conv, body)
                        if (settings.whatsapp_web_bridge_url or "").strip():
                            send_whatsapp_web_message.apply_async(
                                args=[phone, body, str(tenant_uuid)],
                                queue="outbound_sending",
                            )
                        else:
                            send_whatsapp_message.apply_async(
                                args=[phone, body, str(tenant_uuid)],
                                queue="outbound_sending",
                            )
                await set_integration_job_done(db, job_uuid)
                await db.commit()
            except Exception as exc:
                attempt_number = (job.attempts or 0) + 1
                retryable = is_retryable_exception(exc)
                if self.request.retries < self.max_retries and retryable:
                    countdown = compute_backoff_with_jitter(attempt_number)
                    next_retry_at = _utc_now() + timedelta(seconds=countdown)
                    await set_integration_job_failed(
                        db,
                        job_uuid,
                        exc=exc,
                        attempt_number=attempt_number,
                        next_retry_at=next_retry_at,
                        failure_class=type(exc).__name__,
                    )
                    await db.commit()
                    raise self.retry(exc=exc, countdown=countdown)

                await set_integration_job_dead_lettered(
                    db,
                    job_uuid,
                    exc=exc,
                    next_replay_allowed_at=None,
                    failure_class=type(exc).__name__,
                )
                await create_dead_letter_job(
                    db,
                    integration_job_id=job_uuid,
                    tenant_id=tenant_uuid,
                    provider="ai",
                    job_type="inbound_ai_pipeline",
                    queue_name="heavy_ai_jobs",
                    external_event_id=job.external_event_id,
                    correlation_id=job.correlation_id,
                    failure_reason=str(exc),
                    failure_class=type(exc).__name__,
                    retry_count=attempt_number,
                    payload_sanitized=job.payload_sanitized,
                    headers_subset=job.headers_subset,
                )
                await db.commit()
                raise

    _run_async(_runner())


@celery_app.task(bind=True, max_retries=3)
def process_whatsapp_inbound_message_job(
    self,
    integration_job_id: str,
    msg_data: dict[str, Any],
):
    """
    Process a single WhatsApp inbound message and enqueue heavy AI pipeline.
    """

    job_uuid = uuid.UUID(integration_job_id)

    async def _runner() -> None:
        async with async_session_factory() as db:
            await set_integration_job_processing(db, job_uuid)
            await db.commit()

            msg = WAInboundMessage(**msg_data)
            result = None
            try:
                # service will enqueue heavy AI task when integration_job_id is provided
                result = await integration_service._process_inbound_message(
                    db, msg, integration_job_id=job_uuid
                )

                if not result or not result.get("ok"):
                    reason = result.get("error") if isinstance(result, dict) else "processing_failed"
                    exc = ValueError(reason)
                    await set_integration_job_dead_lettered(
                        db,
                        job_uuid,
                        exc=exc,
                        next_replay_allowed_at=None,
                        failure_class=type(exc).__name__,
                    )
                    await create_dead_letter_job(
                        db,
                        integration_job_id=job_uuid,
                        tenant_id=(await db.get(IntegrationJob, job_uuid)).tenant_id
                        if await db.get(IntegrationJob, job_uuid)
                        else None,
                        provider="whatsapp",
                        job_type="wa_inbound_message",
                        queue_name="inbound_processing",
                        external_event_id=msg.wa_message_id,
                        correlation_id=(await db.get(IntegrationJob, job_uuid)).correlation_id
                        if await db.get(IntegrationJob, job_uuid)
                        else None,
                        failure_reason=reason,
                        failure_class=type(exc).__name__,
                        retry_count=((await db.get(IntegrationJob, job_uuid)).attempts or 0) + 1
                        if await db.get(IntegrationJob, job_uuid)
                        else 1,
                        payload_sanitized={"message_type": msg.message_type},
                        headers_subset=None,
                    )
                    await db.commit()
                    return

                if isinstance(result, dict) and result.get("duplicate"):
                    # Service returned duplicate without enqueueing heavy AI.
                    await set_integration_job_done(db, job_uuid)
                    await db.commit()
                    return

                # Leave job in processing state; heavy AI task will mark done/failed.
                await db.commit()
            except Exception as exc:
                job = await db.get(IntegrationJob, job_uuid)
                attempt_number = (job.attempts or 0) + 1 if job else 1
                retryable = is_retryable_exception(exc)
                if self.request.retries < self.max_retries and retryable:
                    countdown = compute_backoff_with_jitter(attempt_number)
                    next_retry_at = _utc_now() + timedelta(seconds=countdown)
                    await set_integration_job_failed(
                        db,
                        job_uuid,
                        exc=exc,
                        attempt_number=attempt_number,
                        next_retry_at=next_retry_at,
                        failure_class=type(exc).__name__,
                    )
                    await db.commit()
                    raise self.retry(exc=exc, countdown=countdown)

                await set_integration_job_dead_lettered(
                    db,
                    job_uuid,
                    exc=exc,
                    next_replay_allowed_at=None,
                    failure_class=type(exc).__name__,
                )
                await create_dead_letter_job(
                    db,
                    integration_job_id=job_uuid,
                    tenant_id=None,
                    provider="whatsapp",
                    job_type="wa_inbound_message",
                    queue_name="inbound_processing",
                    external_event_id=msg.wa_message_id,
                    correlation_id=None,
                    failure_reason=str(exc),
                    failure_class=type(exc).__name__,
                    retry_count=attempt_number,
                    payload_sanitized={"message_type": msg.message_type},
                    headers_subset=None,
                )
                await db.commit()
                raise

    _run_async(_runner())


@celery_app.task(bind=True, max_retries=3)
def process_whatsapp_status_updates_job(
    self,
    statuses_data: list[dict[str, Any]],
):
    """
    Process WhatsApp delivery status updates batch.
    (Not tracked by integration_jobs in this phase.)
    """

    async def _runner() -> None:
        async with async_session_factory() as db:
            for st_data in statuses_data:
                st = WAStatusUpdate(**st_data)
                await integration_service._process_status_update(db, st)
            await db.commit()

    _run_async(_runner())


@celery_app.task(bind=True, max_retries=3)
def process_email_inbound_job(
    self,
    integration_job_id: str,
    payload: dict[str, Any],
):
    job_uuid = uuid.UUID(integration_job_id)

    async def _runner() -> None:
        async with async_session_factory() as db:
            await set_integration_job_processing(db, job_uuid)
            await db.commit()

            try:
                result = await integration_service.handle_email_inbound(
                    db,
                    from_email=payload["from_email"],
                    to_email=payload.get("to_email") or "",
                    subject=payload.get("subject") or "",
                    text=payload["text"],
                    integration_job_id=job_uuid,
                )
                if not result or not result.get("ok"):
                    reason = result.get("error") if isinstance(result, dict) else "processing_failed"
                    exc = ValueError(reason)
                    await set_integration_job_dead_lettered(
                        db,
                        job_uuid,
                        exc=exc,
                        next_replay_allowed_at=None,
                        failure_class=type(exc).__name__,
                    )
                    await create_dead_letter_job(
                        db,
                        integration_job_id=job_uuid,
                        tenant_id=None,
                        provider="email",
                        job_type="email_inbound",
                        queue_name="inbound_processing",
                        external_event_id=None,
                        correlation_id=None,
                        failure_reason=reason,
                        failure_class=type(exc).__name__,
                        retry_count=1,
                        payload_sanitized={"from_email": payload.get("from_email")},
                        headers_subset=None,
                    )
                    await db.commit()
                    return

                await db.commit()
            except Exception as exc:
                job = await db.get(IntegrationJob, job_uuid)
                attempt_number = (job.attempts or 0) + 1 if job else 1
                retryable = is_retryable_exception(exc)
                if self.request.retries < self.max_retries and retryable:
                    countdown = compute_backoff_with_jitter(attempt_number)
                    next_retry_at = _utc_now() + timedelta(seconds=countdown)
                    await set_integration_job_failed(
                        db,
                        job_uuid,
                        exc=exc,
                        attempt_number=attempt_number,
                        next_retry_at=next_retry_at,
                        failure_class=type(exc).__name__,
                    )
                    await db.commit()
                    raise self.retry(exc=exc, countdown=countdown)

                await set_integration_job_dead_lettered(
                    db,
                    job_uuid,
                    exc=exc,
                    next_replay_allowed_at=None,
                    failure_class=type(exc).__name__,
                )
                await create_dead_letter_job(
                    db,
                    integration_job_id=job_uuid,
                    tenant_id=None,
                    provider="email",
                    job_type="email_inbound",
                    queue_name="inbound_processing",
                    external_event_id=None,
                    correlation_id=None,
                    failure_reason=str(exc),
                    failure_class=type(exc).__name__,
                    retry_count=attempt_number,
                    payload_sanitized={"from_email": payload.get("from_email")},
                    headers_subset=None,
                )
                await db.commit()
                raise

    _run_async(_runner())


@celery_app.task(bind=True, max_retries=3)
def process_telegram_inbound_job(
    self,
    integration_job_id: str,
    tenant_id: str,
    inbound_data: dict[str, Any],
):
    job_uuid = uuid.UUID(integration_job_id)
    tenant_uuid = uuid.UUID(tenant_id)

    async def _runner() -> None:
        async with async_session_factory() as db:
            await set_integration_job_processing(db, job_uuid)
            await db.commit()
            inbound = TelegramInboundMessage(**inbound_data)
            try:
                result = await integration_service.handle_telegram_inbound(
                    db,
                    tenant_id=tenant_uuid,
                    inbound=inbound,
                    integration_job_id=job_uuid,
                )
                if not result or not result.get("ok"):
                    exc = ValueError("telegram_processing_failed")
                    await set_integration_job_dead_lettered(
                        db,
                        job_uuid,
                        exc=exc,
                        next_replay_allowed_at=None,
                        failure_class=type(exc).__name__,
                    )
                    await create_dead_letter_job(
                        db,
                        integration_job_id=job_uuid,
                        tenant_id=tenant_uuid,
                        provider="telegram",
                        job_type="telegram_inbound",
                        queue_name="inbound_processing",
                        external_event_id=inbound.external_event_id,
                        correlation_id=None,
                        failure_reason=str(exc),
                        failure_class=type(exc).__name__,
                        retry_count=1,
                        payload_sanitized={"from_user_id": inbound.from_user_id},
                        headers_subset=None,
                    )
                    await db.commit()
                    return
                await db.commit()
            except Exception as exc:
                job = await db.get(IntegrationJob, job_uuid)
                attempt_number = (job.attempts or 0) + 1 if job else 1
                retryable = is_retryable_exception(exc)
                if self.request.retries < self.max_retries and retryable:
                    countdown = compute_backoff_with_jitter(attempt_number)
                    next_retry_at = _utc_now() + timedelta(seconds=countdown)
                    await set_integration_job_failed(
                        db,
                        job_uuid,
                        exc=exc,
                        attempt_number=attempt_number,
                        next_retry_at=next_retry_at,
                        failure_class=type(exc).__name__,
                    )
                    await db.commit()
                    raise self.retry(exc=exc, countdown=countdown)
                await set_integration_job_dead_lettered(
                    db,
                    job_uuid,
                    exc=exc,
                    next_replay_allowed_at=None,
                    failure_class=type(exc).__name__,
                )
                await create_dead_letter_job(
                    db,
                    integration_job_id=job_uuid,
                    tenant_id=tenant_uuid,
                    provider="telegram",
                    job_type="telegram_inbound",
                    queue_name="inbound_processing",
                    external_event_id=inbound.external_event_id,
                    correlation_id=None,
                    failure_reason=str(exc),
                    failure_class=type(exc).__name__,
                    retry_count=attempt_number,
                    payload_sanitized={"from_user_id": inbound.from_user_id},
                    headers_subset=None,
                )
                await db.commit()
                raise

    _run_async(_runner())

