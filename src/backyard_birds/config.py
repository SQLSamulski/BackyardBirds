"""Stable display configuration; runtime integration settings come later."""

from typing import Final

SCREEN_SIZE: Final[tuple[int, int]] = (800, 480)
SCREEN_MODE: Final[str] = "1"
DEFAULT_INK_STYLE: Final[str] = "floyd-steinberg"
DEFAULT_TIMEZONE: Final[str] = "America/New_York"
SCREEN_NAMES: Final[tuple[str, ...]] = ("backyard", "activity", "field_guide")
