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


# =========================
#  TASK MANAGER
# =========================

class TaskManager:
    """
    In-memory manager for Tasks and Subtasks.

    Responsibilities:
      - Create tasks and subtasks
      - Store them in dictionaries
      - Provide helper methods for:
          - listing tasks
          - getting tasks that match a category + energy level
          - marking subtasks complete

    Later, we'll extend this to:
      - load/save to disk (JSON or SQLite)
      - support templates and recurrence
      - integrate with a Sprite (XP on completion)
    """

    def __init__(self) -> None:
        # Internal storage:
        # We'll keep tasks in dict keyed by task.id for fast lookup.
        self._tasks: Dict[int, Task] = {}

        # Very simple in-memory ID counters
        # In real app w persistence, these would be loaded/saved too.
        self._next_task_id: int = 1
        self._next_subtask_id: int = 1

    
    # ---------- ID helpers ----------
    def _generate_task_id(self) -> int:
        task_id = self._next_task_id
        self._next_subtask_id += 1
        return task_id
    
    def _generate_subtask_id(self) -> int:
        subtask_id = self._next_subtask_id
        self._next_subtask_id += 1
        return subtask_id
    

    # ---------- Creation methods ----------
    def create_task(
            self,
            title: str,
            category: Category,
            subtask_specs: List[tuple[str, EnergyLevel]],
    ) -> Task:
        """
        Create a new Task and its Subtasks in one call.

        Parameters:
          title: human-readable task title ("Clean the kitchen").
          category: one of the Category enum values.
          subtask_specs: list of (title, energy_level) for each subtask.

        Returns:
          The created Task object.
        """
        task_id = self._generate_task_id()

        subtasks: List[Subtask] = []
        for subtask_title, energy_level in subtask_specs:
            subtask = Subtask(
                id=self._generate_subtask_id(),
                title=subtask_title,
                energy_level=energy_level,
                completed=False,
            )
            subtasks.append(subtask)

        task = Task(
            id=task_id,
            title=title,
            category=category,
            subtasks=subtasks,
        )
        self._tasks[task_id] = task
        return task
    

    # ---------- Query methods ----------
    def get_task(self, task_id:int) -> Optional[Task]:
        """Return Task by ID, or None if doesn't exist."""
        return self._tasks.get(task_id)
    
    def list_tasks(self, category:Optional[Category] = None, include_completed: bool = True,) -> List[Task]:
        """
        Return tasks, optionally filtered by category and completion status.

        Parameters:
          category:
            - if None, include all categories.
            - if a Category enum value, filter to that category only.
          include_completed:
            - if True (default), include tasks that are fully completed.
            - if False, return only tasks that are not fully completed.
        """
        results = list(self._tasks.values())

        if category is not None:
            results = [
                t for t in results
                if t.category == category
            ]
        
        if not include_completed:
            results = [
                t for t in results
                if not t.is_completed
            ]
        
        # Sort by category then title, etc.
        results.sort(key=lambda t: (t.category.value, t.title.lower()))
        return results

    def find_best_task_for_energy(self, energy: EnergyLevel, category: Optional[Category] = None,) -> Optional[Task]:
        """
        Very simple "what should I do now?" helper.

        For now, the rule is:
          - Filter tasks by category (if provided) and not fully completed.
          - From those, pick the one with:
              - at least one visible subtask that isn't completed yet
              - smallest number of remaining visible subtasks (tiny wins first)

        Can replace this later with smarter logic
        (e.g., priority, due dates, streaks).
        """
        candidates = self.list_tasks(
            category=category,
            include_completed=False,
        )

        best_task: Optional[Task] = None
        best_remaining = None

        for task in candidates:
            visible_subtasks = task.visible_subtasks_for_energy(energy)
            remaining = sum(not s.completed for s in visible_subtasks)

            # If there are no visible subtasks left (for this energy), skip
            if remaining == 0:
                continue

            if best_task is None or remaining < best_remaining:
                best_task = task
                best_remaining = remaining

        return best_task
    

    # ---------- Mutation methods (dopamine section) ----------
    def complete_subtask(self, task_id: int, subtask_id: int) -> bool:
        """
        Mark a specific subtask as complete.

        Returns:
          True if the subtask was found and marked complete.
          False if task or subtask not found.

        This is where we'd also:
          - award XP to your sprite
          - log the completion time
          - trigger encouragement messages
        """
        task = self.get_task(task_id)
        if task is None:
            return False
        
        for subtask in task.subtasks:
            if subtask.id == subtask_id:
                subtask.completed = True
                return True
        
        return False
    
    def reset_subtask(self, task_id: int, subtask_id: int) -> bool:
        """
        Un-complete a subtask (in case clicked it by accident).

        Same return semantics as complete_subtask().
        """
        task = self.get_task(task_id)
        if task is None:
            return False
        
        for subtask in task.subtasks:
            if subtask.id == subtask_id:
                subtask.completed = False
                return True
        
        return False


# =========================
#  QUICK DEMO USAGE
# =========================

if __name__ == "__main__":
    """
    This block only runs if you execute this file directly:

        python core_models.py

    It's a tiny sanity check showing how to:
      - create a "Clean the kitchen" task
      - grab it
      - view subtasks for a given energy level
      - mark a subtask complete
    """
    manager = TaskManager()

    # Define your Clean the kitchen task with subtasks & energy levels
    kitchen_task = manager.create_task(
        title="Clean the kitchen",
        category=Category.CLEANING,
        subtask_specs=[
            # LOW energy subtasks (minimum version)
            ("Load dishwasher", EnergyLevel.LOW),
            ("Wipe counters", EnergyLevel.LOW),
            ("Take out trash", EnergyLevel.LOW),

            # MEDIUM energy subtasks (add on top of LOW)
            ("Sweep floor", EnergyLevel.MEDIUM),
            ("Wipe down stove", EnergyLevel.MEDIUM),

            # HIGH energy subtasks (add on top of LOW + MED)
            ("Unload dishwasher", EnergyLevel.HIGH),
            ("Mop floor", EnergyLevel.HIGH),
        ],
    )

    # Example: you're currently at LOW energy
    current_energy = EnergyLevel.LOW
    visible = kitchen_task.visible_subtasks_for_energy(current_energy)

    print(f"Current energy: {current_energy.name}")
    print("Visible subtasks:")
    for s in visible:
        print(f"  - [{ 'x' if s.completed else ' ' }] {s.title}")

    # Mark the first visible subtask as complete
    if visible:
        first_subtask = visible[0]
        manager.complete_subtask(task_id=kitchen_task.id, subtask_id=first_subtask.id)

    print("\nAfter completing one subtask:")
    for s in kitchen_task.visible_subtasks_for_energy(current_energy):
        print(f"  - [{ 'x' if s.completed else ' ' }] {s.title}")

    print(f"\nTask progress: {kitchen_task.completed_subtasks}/{kitchen_task.total_subtasks} "
          f"({kitchen_task.progress_ratio*100:.0f}%)")