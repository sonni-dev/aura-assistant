"""
core_models.py

This file defines the core "brain" of task system:
- EnergyLevel: LOW / MEDIUM / HIGH
- Category: task categories (Cleaning, Coding, etc.)
- Subtask: a single small action (with its own energy level and completion)
- Task: a higher-level task made of subtasks
- TaskManager: in-memory store and helper methods

Later:
- add persistence (saving to JSON/SQLite)
- add templates and recurrence
- hook this into a PySide6 UI
"""

from __future__ import annotations  # allows type hints that reference classes defined later
from dataclasses import dataclass, field
from enum import IntEnum, Enum
from typing import List, Dict, Optional


# =========================
#  ENUMS
# =========================

class EnergyLevel(IntEnum):
    """
    Represents how much energy a subtask or view requires.

    IntEnum (instead of plain Enum) means each level *is* also an int:
        LOW = 1, MEDIUM = 2, HIGH = 3

    That lets us do comparisons like:
        if subtask.energy_level <= current_energy:
            # show this subtask

    So when current_energy == MEDIUM (2), all subtasks with energy 1 or 2 show up.
    """
    LOW = 1
    MEDIUM = 2
    HIGH = 3


class Category(Enum):
    """
    Your main categories. Value is the human-readable label.
    """
    WORK = 'Work'
    CODING = 'Coding / Personal Projects'
    CLEANING = 'Cleaning'
    ADULTING = 'Adulting'
    DOBY = 'Doby'
    SOCIAL = 'Social'
    ERRANDS = 'Errands'
    SELFCARE = 'Self Care'

