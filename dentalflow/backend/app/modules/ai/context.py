"""Build unified AI context payload for classify/chat (tenant profile, catalog, KB)."""
import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.tenant.service import (
    get_tenant,
    list_branches,
    list_doctors,
    list_services,
    list_service_availability,
    list_scenarios,
)
from app.modules.knowledge_base.service import get_tenant_knowledge_context


async def build_ai_context(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    *,
    language: str | None = None,
    include_catalog: bool = True,
    include_kb: bool = True,
    kb_limit: int = 10,
) -> str:
    """Build a single string block for AI system prompt: tenantProfile + catalogState + kbState."""
    parts = []
    tenant = await get_tenant(db, tenant_id)
    if tenant:
        parts.append(f"Клиника: {tenant.name}.")
    if include_catalog:
        branches = await list_branches(db, tenant_id)
        doctors = await list_doctors(db, tenant_id)
        services = await list_services(db, tenant_id)
        availability = await list_service_availability(db, tenant_id)
        branch_names = {b.id: b.name for b in branches}
        doctor_names = {d.id: d.full_name for d in doctors}
        service_names = {s.id: s.name for s in services}
        if availability:
            combos = []
            seen = set()
            for a in availability:
                key = (a.service_id, a.doctor_id, a.branch_id)
                if key in seen:
                    continue
                seen.add(key)
                sn = service_names.get(a.service_id, str(a.service_id)[:8])
                dn = doctor_names.get(a.doctor_id, str(a.doctor_id)[:8])
                bn = branch_names.get(a.branch_id, str(a.branch_id)[:8])
                combos.append(f"{sn} — {dn} — {bn}")
            if combos:
                parts.append("Доступные для записи комбинации (услуга — врач — филиал): " + "; ".join(combos[:30]))
        if branches and not availability:
            parts.append("Филиалы: " + ", ".join(b.name for b in branches[:20]))
        if doctors and not availability:
            parts.append("Врачи: " + ", ".join(d.full_name for d in doctors[:20]))
        if services and not availability:
            parts.append("Услуги: " + ", ".join(s.name for s in services[:20]))
        # Booking scenarios (multi-step rules)
        scenarios = await list_scenarios(db, tenant_id)
        if scenarios:
            scenario_lines = []
            for sc in scenarios:
                step_strs = [f"шаг {s.step_order} — {service_names.get(s.service_id, str(s.service_id)[:8])}" for s in sc.steps]
                scenario_lines.append(f"{sc.name}: " + "; ".join(step_strs))
            parts.append("Сценарии записи: " + " | ".join(scenario_lines))
            parts.append(
                "Для записи на услугу не с первого шага клиент должен уже иметь выполненную или запланированную предыдущую по порядку "
                "(например, для записи на лечение нужна консультация)."
            )
            parts.append(
                "Правило: для записи на услугу из сценария клиент должен сначала пройти предыдущие шаги. "
                "Если клиент просит запись на лечение/диагностику и не проходил консультацию — предложи сначала консультацию (или первый недостающий шаг)."
            )
    if include_kb:
        kb = await get_tenant_knowledge_context(db, tenant_id, limit=kb_limit, language=language)
        if kb:
            parts.append(kb)
    return "\n\n".join(parts) if parts else ""
