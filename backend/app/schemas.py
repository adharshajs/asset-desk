from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

from . import cleaning as c

REQUIRED_FIELDS = {"device_type", "manufacturer", "model", "status", "country"}
EDITABLE_FIELDS = [
    "serial_number", "device_type", "manufacturer", "model", "status",
    "assigned_to", "country", "purchase_date", "warranty_end", "cost",
]


class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_tag: str
    serial_number: str | None
    device_type: str
    manufacturer: str
    model: str
    status: str
    assigned_to: str | None
    country: str
    purchase_date: date | None
    warranty_end: date | None
    cost: float | None
    issues: list[str] = []


class DevicePage(BaseModel):
    items: list[DeviceOut]
    total: int
    page: int
    page_size: int


class DeviceUpdate(BaseModel):
    """PATCH body. Only fields that are sent are changed; null clears optional fields."""

    model_config = ConfigDict(extra="forbid")

    serial_number: str | None = None
    device_type: str | None = None
    manufacturer: str | None = None
    model: str | None = None
    status: str | None = None
    assigned_to: str | None = None
    country: str | None = None
    purchase_date: date | None = None
    warranty_end: date | None = None
    cost: float | None = None

    @field_validator("serial_number", "assigned_to", "model", mode="before")
    @classmethod
    def _strip(cls, v):
        if isinstance(v, str):
            v = v.strip()
            return v or None
        return v

    @field_validator("device_type")
    @classmethod
    def _type(cls, v):
        if v is None:
            return v
        v = v.strip().lower()
        if v not in c.DEVICE_TYPES:
            raise ValueError(f"must be one of {c.DEVICE_TYPES}")
        return v

    @field_validator("status")
    @classmethod
    def _status(cls, v):
        if v is None:
            return v
        out = c.normalize_status(v)
        if not out:
            raise ValueError(f"must be one of {c.STATUSES}")
        return out

    @field_validator("country")
    @classmethod
    def _country(cls, v):
        if v is None:
            return v
        out = c.normalize_country(v)
        if not out:
            raise ValueError(f"must be one of {c.COUNTRIES}")
        return out

    @field_validator("manufacturer")
    @classmethod
    def _manufacturer(cls, v):
        if v is None:
            return v
        return c.normalize_manufacturer(v) or v.strip()

    @field_validator("cost")
    @classmethod
    def _cost(cls, v):
        if v is not None and v < 0:
            raise ValueError("must not be negative")
        return v


class SuggestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: int
    asset_tag: str | None = None
    field: str
    current_value: str | None
    suggested_value: str | None
    reason: str
    confidence: Literal["low", "medium", "high"]
    source: str
    status: str
    created_at: datetime
