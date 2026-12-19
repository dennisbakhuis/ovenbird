"""Bodies of the pump settings router (:mod:`ovenbird.api.pump_api`)."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from ovenbird.api.models.base import ApiModel, Number, Scalar, absent
from ovenbird.api.models.control import CommandEvent

type OwnerName = Literal["operator", "controller", "pump"]


class PumpWrite(ApiModel):
    """The last operator write of a setting and how it ended."""

    at: str
    by: str
    from_: int | None = Field(alias="from")
    to: int | None
    status: str | None


class PumpSetting(ApiModel):
    """One row of the pump settings; only the writable rows carry the write keys.

    A pro setting carries ``"pro": true``; it is writable only in pro mode.
    """

    id: str
    signal: str
    value: Scalar
    unit: str | None
    label: str | None
    fresh: bool
    age: Number | None
    supported: bool
    access: Literal["read", "write"]
    owner: OwnerName
    command: str = absent()
    min: int = absent()
    max: int = absent()
    last_write: PumpWrite | None = absent()
    pro: bool = absent()


class PumpProfileInfo(ApiModel):
    """The model profile matched by ``Heat_Pump_Model``."""

    name: str
    source: str


class PumpActionRefusal(ApiModel):
    """Why a one-shot action cannot be requested now (a refusal code and its message)."""

    code: str
    message: str


class PumpActionInfo(ApiModel):
    """One one-shot action: its command, the report that verifies it, whether it is possible."""

    id: Literal["force_defrost", "error_reset"]
    command: str
    signal: str
    done: int | str
    timeout_s: Number
    available: bool
    refusal: PumpActionRefusal | None
    last: PumpWrite | None


class PumpSettingsPage(ApiModel):
    """``GET pump/settings``: writability, the model and its profile, pro mode, rows, actions."""

    writable: bool
    refusals: list[str]
    model: Scalar
    profile: PumpProfileInfo | None
    pro: bool
    settings: list[PumpSetting]
    actions: list[PumpActionInfo]


class PumpWriteResult(ApiModel):
    """``202`` of ``POST pump/settings/{id}`` and ``POST pump/actions/{id}``: the queued event."""

    command: CommandEvent
