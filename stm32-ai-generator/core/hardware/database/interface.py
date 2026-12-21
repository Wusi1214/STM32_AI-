"""MCU 能力库接口（规范 5.6 / 6.2）。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

TRUST_LEVELS = (
    "OFFICIAL_VERIFIED",
    "TOOL_EXTRACTED",
    "COMMUNITY_SOURCE",
    "UNKNOWN",
)


@dataclass(frozen=True)
class Provenance:
    source_type: str
    document: str | None = None
    revision: str | None = None
    page: int | None = None
    verified_by: str | None = None
    verified_date: str | None = None


@dataclass(frozen=True)
class DeviceCapability:
    name: str
    family: str
    package: str | None
    peripherals: tuple[str, ...]
    dma_requests: tuple[str, ...]
    pin_capabilities: dict[str, tuple[str, ...]]
    trust: str = "UNKNOWN"
    provenance: Provenance | None = None

    @property
    def official(self) -> bool:
        return self.trust == "OFFICIAL_VERIFIED"


class McuCapabilityProvider(Protocol):
    def get_device(self, mcu_name: str) -> DeviceCapability | None: ...

    def get_package(self, mcu_name: str) -> str | None: ...

    def get_pin_capabilities(
        self, mcu_name: str, pin_name: str
    ) -> tuple[str, ...] | None: ...

    def get_peripherals(self, mcu_name: str) -> tuple[str, ...] | None: ...

    def get_dma_capabilities(self, mcu_name: str) -> tuple[str, ...] | None: ...
