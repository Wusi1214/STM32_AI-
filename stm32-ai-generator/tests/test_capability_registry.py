"""MCU 能力库注册表测试。"""

from __future__ import annotations

from pathlib import Path

from core.hardware.database.registry import JsonCapabilityRegistry
from core.paths import DEFAULT_MCU_DATABASE


def test_registry_loads_default_dataset() -> None:
    registry = JsonCapabilityRegistry.load(DEFAULT_MCU_DATABASE)

    device = registry.get_device("STM32G431CBT6")

    assert device is not None
    assert device.family == "STM32G4"
    assert device.package == "LQFP48"
    assert "USART1" in device.peripherals
    assert device.trust == "COMMUNITY_SOURCE"
    assert device.official is False


def test_registry_wildcard_lookup_both_directions() -> None:
    registry = JsonCapabilityRegistry.load(DEFAULT_MCU_DATABASE)

    assert registry.get_device("STM32G431CBTx") is not None
    assert registry.get_device("STM32G431CBT6") is not None
    assert registry.get_device("STM32F103C8T6") is None


def test_pin_and_peripheral_queries() -> None:
    registry = JsonCapabilityRegistry.load(DEFAULT_MCU_DATABASE)

    assert registry.get_package("STM32G431CBT6") == "LQFP48"
    assert "USART1_TX" in (registry.get_pin_capabilities("STM32G431CBT6", "PA9") or ())
    assert registry.get_pin_capabilities("STM32G431CBT6", "PZ99") is None
    assert "USART1_RX" in (registry.get_dma_capabilities("STM32G431CBT6") or ())


def test_missing_database_root_returns_empty_registry(tmp_path: Path) -> None:
    registry = JsonCapabilityRegistry.load(tmp_path / "missing")

    assert registry.devices == ()
    assert registry.get_device("STM32G431CBT6") is None
