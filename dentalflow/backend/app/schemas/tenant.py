from datetime import date, time
from uuid import UUID

from pydantic import BaseModel, field_validator, model_validator


class TenantResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    plan: str
    is_active: bool
    ai_appointments_mutations: str | None = None

    class Config:
        from_attributes = True


class TenantSettingsPatch(BaseModel):
    """Partial settings stored on tenants.settings (JSONB)."""

    ai_appointments_mutations: str | None = None


class ClinicCreate(BaseModel):
    name: str
    address: str | None = None
    phone: str | None = None


class ClinicResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    address: str | None
    phone: str | None

    class Config:
        from_attributes = True


class BranchCreate(BaseModel):
    clinic_id: UUID
    name: str
    address: str | None = None
    timezone: str = "UTC"
    is_active: bool = True


class BranchResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    clinic_id: UUID
    name: str
    address: str | None
    timezone: str
    is_active: bool

    class Config:
        from_attributes = True


class BranchUpdate(BaseModel):
    name: str | None = None
    address: str | None = None
    timezone: str | None = None
    is_active: bool | None = None


class DoctorCreate(BaseModel):
    full_name: str
    specialization: str | None = None
    branch_ids: list[UUID]
    is_active: bool = True


class DoctorUpdate(BaseModel):
    full_name: str | None = None
    specialization: str | None = None
    is_active: bool | None = None


class DoctorResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    full_name: str
    specialization: str | None
    is_active: bool

    class Config:
        from_attributes = True


class ServiceUpdate(BaseModel):
    name: str | None = None
    duration_minutes: int | None = None
    buffer_minutes: int | None = None
    price: float | None = None
    is_active: bool | None = None


class ServiceCreate(BaseModel):
    name: str
    duration_minutes: int
    buffer_minutes: int = 0
    price: float | None = None
    is_active: bool = True

    @field_validator("duration_minutes", "buffer_minutes")
    @classmethod
    def positive_minutes(cls, v: int) -> int:
        if v < 0:
            raise ValueError("must be >= 0")
        if v > 480:
            raise ValueError("must be <= 480")
        return v

    @field_validator("duration_minutes")
    @classmethod
    def duration_positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("duration_minutes must be >= 1")
        return v


class ServiceResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    duration_minutes: int
    buffer_minutes: int
    price: float | None
    is_active: bool

    class Config:
        from_attributes = True


class ServiceAvailabilityCreate(BaseModel):
    service_id: UUID
    doctor_id: UUID
    branch_id: UUID


class ServiceAvailabilityResponse(BaseModel):
    service_id: UUID
    doctor_id: UUID
    branch_id: UUID

    class Config:
        from_attributes = True


class WorkingHoursResponse(BaseModel):
    id: UUID
    doctor_id: UUID | None
    branch_id: UUID | None
    day_of_week: int
    start_time: time
    end_time: time

    class Config:
        from_attributes = True


class WorkingHoursCreate(BaseModel):
    doctor_id: UUID | None = None
    branch_id: UUID | None = None
    day_of_week: int
    start_time: time
    end_time: time

    @field_validator("day_of_week")
    @classmethod
    def day_of_week_range(cls, v: int) -> int:
        if not 0 <= v <= 6:
            raise ValueError("day_of_week must be 0-6 (Monday-Sunday)")
        return v

    @model_validator(mode="after")
    def end_after_start(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class HolidayCreate(BaseModel):
    branch_id: UUID | None = None
    date: date
    description: str | None = None


class ScheduleTemplateCreate(BaseModel):
    name: str
    description: str | None = None
    config: dict | None = None


class ScheduleTemplateResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    description: str | None
    config: dict | None

    class Config:
        from_attributes = True


# Booking scenarios (multi-step flows)
class ScenarioStepCreate(BaseModel):
    service_id: UUID
    step_order: int


class ScenarioStepResponse(BaseModel):
    id: UUID
    scenario_id: UUID
    service_id: UUID
    step_order: int

    class Config:
        from_attributes = True


class ScenarioCreate(BaseModel):
    name: str
    sort_order: int = 0
    steps: list[ScenarioStepCreate]


class ScenarioUpdate(BaseModel):
    name: str | None = None
    sort_order: int | None = None
    steps: list[ScenarioStepCreate] | None = None


class ScenarioResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    sort_order: int
    steps: list[ScenarioStepResponse] = []

    class Config:
        from_attributes = True
