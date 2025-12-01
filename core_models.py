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

# =========================
#  DATA CLASSES
# =========================


@dataclass
class Subtask:
    """
    A single small, actionable step.

    Example:
        title="Load dishwasher", energy_level=EnergyLevel.LOW

    Each Subtask tracks its own completion so you get
    incremental dopamine hits as you chip away at a bigger Task.
    """
    id: int
    title: str
    energy_level: EnergyLevel
    completed: bool = False


@dataclass
class Task:
    """
    A higher-level task composed of multiple Subtasks.

    Example:
        title: "Clean the kitchen"
        category: Category.CLEANING
        subtasks:
            - LOW:  load dishwasher, wipe counters, take out trash
            - MED:  sweep floor, wipe down stove
            - HIGH: unload dishwasher, mop floor

    The rule we use:
      - LOW energy view: show only LOW subtasks
      - MEDIUM energy view: show LOW + MEDIUM subtasks
      - HIGH energy view: show LOW + MEDIUM + HIGH subtasks
    """
    id: int
    title: str
    category: Category
    subtasks: List[Subtask] = field(default_factory=list)

    def visible_subtasks_for_energy(self, energy:EnergyLevel) -> List[Subtask]:
        """
        Return the subtasks that should be visible for a given energy level.

        Logic:
          - If current energy is LOW:   show subtasks where energy_level <= LOW
          - If current energy is MEDIUM: show subtasks where energy_level <= MEDIUM
          - If current energy is HIGH:   show subtasks where energy_level <= HIGH

        Because EnergyLevel is an IntEnum, we can compare them numerically.
        """
        return [
            s for s in self.subtasks
            if s.energy_level <= energy
        ]
    
    @property
    def total_subtasks(self) -> int:
        """How many subtasks exist for this task (all energy levels)."""
        return len(self.subtasks)
    
    @property
    def completed_subtasks(self) -> int:
        """How many subtasks are currently marked complete."""
        return sum(1 for s in self.subtasks if s.completed)
    
    @property
    def progress_ratio(self) -> float:
        """
        Return float between 0.0 and 1.0 representing how 'done' this task is.
        Can use this to drive a progress bar in the UI.
        """
        if self.total_subtasks == 0:
            return 0.0
        return self.completed_subtasks / self.total_subtasks
    
    @property
    def is_completed(self) -> bool:
        """Task is considered complete if all subtasks are complete."""
        return self.total_subtasks > 0 and self.completed_subtasks == self.total_subtasks
    