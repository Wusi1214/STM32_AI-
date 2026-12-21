"""仓库内固定路径。"""

from pathlib import Path

GENERATOR_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = GENERATOR_ROOT / "schemas"
DEFAULT_PROJECT_SCHEMA = SCHEMA_DIR / "project.schema.json"
DEFAULT_HARDWARE_SCHEMA = SCHEMA_DIR / "hardware-resource.schema.json"
DEFAULT_MCU_DATABASE = GENERATOR_ROOT / "database" / "mcu"
