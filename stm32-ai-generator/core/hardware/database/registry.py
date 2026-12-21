"""版本化 MCU 能力库：JSON 只读数据源。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.hardware.database.interface import DeviceCapability, Provenance


@dataclass
class JsonCapabilityRegistry:
    devices: tuple[DeviceCapability, ...] = ()

    @classmethod
    def load(cls, root: Path) -> "JsonCapabilityRegistry":
        if not root.is_dir():
            return cls()

        devices: list[DeviceCapability] = []
        for path in sorted(root.rglob("*.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            for item in payload.get("devices", []):
                device = _parse_device(item)
                if device is not None:
                    devices.append(device)
        return cls(devices=tuple(devices))

    def get_device(self, mcu_name: str) -> DeviceCapability | None:
        target = mcu_name.strip().upper()
        for device in self.devices:
            name = device.name.upper()
            if name == target:
                return device
            if name.endswith("X") and target.startswith(name[:-1]):
                return device
            if target.endswith("X") and name.startswith(target[:-1]):
                return device
        return None

    def get_package(self, mcu_name: str) -> str | None:
        device = self.get_device(mcu_name)
        return device.package if device else None

    def get_pin_capabilities(
        self, mcu_name: str, pin_name: str
    ) -> tuple[str, ...] | None:
        device = self.get_device(mcu_name)
        if device is None:
            return None
        return device.pin_capabilities.get(pin_name)

    def get_peripherals(self, mcu_name: str) -> tuple[str, ...] | None:
        device = self.get_device(mcu_name)
        return device.peripherals if device else None

    def get_dma_capabilities(self, mcu_name: str) -> tuple[str, ...] | None:
        device = self.get_device(mcu_name)
        return device.dma_requests if device else None


def _parse_device(item: Any) -> DeviceCapability | None:
    if not isinstance(item, dict) or not isinstance(item.get("name"), str):
        return None

    provenance = item.get("provenance")
    parsed_provenance = None
    if isinstance(provenance, dict):
        parsed_provenance = Provenance(
            source_type=str(provenance.get("source_type", "UNKNOWN")),
            document=provenance.get("document"),
            revision=provenance.get("revision"),
            page=provenance.get("page"),
            verified_by=provenance.get("verified_by"),
            verified_date=provenance.get("verified_date"),
        )

    pin_capabilities: dict[str, tuple[str, ...]] = {}
    raw_pins = item.get("pin_capabilities")
    if isinstance(raw_pins, dict):
        for pin, signals in raw_pins.items():
            if isinstance(pin, str) and isinstance(signals, list):
                pin_capabilities[pin] = tuple(
                    signal for signal in signals if isinstance(signal, str)
                )

    return DeviceCapability(
        name=item["name"],
        family=str(item.get("family", "")),
        package=item.get("package"),
        peripherals=tuple(
            name for name in item.get("peripherals", []) if isinstance(name, str)
        ),
        dma_requests=tuple(
            name for name in item.get("dma_requests", []) if isinstance(name, str)
        ),
        pin_capabilities=pin_capabilities,
        trust=str(item.get("trust", "UNKNOWN")),
        provenance=parsed_provenance,
    )
