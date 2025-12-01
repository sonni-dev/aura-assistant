"""
core_models_and_sprite.py

This file defines the core "brain" of your system:
- EnergyLevel: LOW / MEDIUM / HIGH
- Category: your task categories (Cleaning, Coding, etc.)
- Subtask: a single small action (with its own energy level and completion)
- Task: a higher-level task made of subtasks
- SpriteState: your "Cortana-like" companion (XP, levels, stats)
- TaskManager: manages tasks AND applies XP rewards to the sprite

Later we'll:
- add persistence (saving/loading to JSON/SQLite)
- add templates and recurrence
- hook this into PySide6 widgets for your HUD UI
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import IntEnum, Enum
from typing import List, Dict, Optional


# =========================
#  ENUMS
# =========================

class EnergyLevel(IntEnum):
    """
    Represents how much energy a subtask or view requires.

    IntEnum is like Enum, but the members also behave like integers.
    We explicitly assign numbers so comparisons work:

        LOW = 1
        MEDIUM = 2
        HIGH = 3

    That means we can do things like:
        if subtask.energy_level <= current_energy:
            # it's visible at this energy

    So at MEDIUM (2) energy, you'll see LOW (1) + MEDIUM (2) subtasks.
    """
    LOW = 1
    MEDIUM = 2
    HIGH = 3


class Category(Enum):
    """
    Your main categories. The .value is the human-readable label.
    """
    CLEANING = "Cleaning"
    CODING = "Coding / Personal Projects"
    ADULTING = "Adulting"
    ERRANDS = "Errands"
    DOBY = "Doby (Pet Care)"
    BONUS = "Bonus"


# =========================
#  DATA CLASSES: TASKS
# =========================

@dataclass
class Subtask:
    """
    A single small, actionable step.

    Example:
        title="Load dishwasher", energy_level=EnergyLevel.LOW

    Each Subtask tracks its own completion so you get incremental
    dopamine hits as you chip away at a bigger Task.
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
      - LOW energy view:    show only LOW subtasks
      - MEDIUM energy view: show LOW + MEDIUM subtasks
      - HIGH energy view:   show LOW + MEDIUM + HIGH subtasks
    """
    id: int
    title: str
    category: Category
    subtasks: List[Subtask] = field(default_factory=list)

    def visible_subtasks_for_energy(self, energy: EnergyLevel) -> List[Subtask]:
        """
        Return the subtasks that should be visible for a given energy level.

        Because EnergyLevel is an IntEnum, we can use <= comparisons:
          - If current energy is LOW (1):   show subtasks where energy_level <= 1
          - If current energy is MEDIUM (2): show energy_level <= 2
          - If current energy is HIGH (3):   show energy_level <= 3
        """
        return [s for s in self.subtasks if s.energy_level <= energy]

    @property
    def total_subtasks(self) -> int:
        """How many subtasks exist for this task (all energy levels)."""
        return len(self.subtasks)

    @property
    def completed_subtasks(self) -> int:
        """How many subtasks are currently marked as completed."""
        return sum(1 for s in self.subtasks if s.completed)

    @property
    def progress_ratio(self) -> float:
        """
        Returns a float between 0.0 and 1.0 representing how "done" this task is.
        You can use this to drive a progress bar in the UI.
        """
        if self.total_subtasks == 0:
            return 0.0
        return self.completed_subtasks / self.total_subtasks

    @property
    def is_completed(self) -> bool:
        """The task is considered complete if all subtasks are complete."""
        return self.total_subtasks > 0 and self.completed_subtasks == self.total_subtasks


# =========================
#  DATA CLASSES: SPRITE
# =========================

@dataclass
class SpriteState:
    """
    In-memory state for your companion sprite.

    This is just "numbers and flags" – it doesn't care about UI.
    The UI layer will read these values to draw level, XP bar, mood, etc.
    """
    name: str = "AURA"          # we can rename later if you want
    level: int = 1
    xp: int = 0                 # current XP *within* this level
    xp_for_next_level: int = 100  # how much XP is needed to reach the next level

    total_tasks_completed: int = 0
    total_subtasks_completed: int = 0

    # You can expand this later:
    mood: str = "neutral"       # e.g., "cheerful", "encouraging", "tired", etc.


@dataclass
class SpriteReward:
    """
    A summary of what happened when a subtask was completed.

    The idea is:
      - TaskManager.complete_subtask(...) returns a SpriteReward object.
      - The UI can use this to:
          * show how much XP you got
          * show a level-up animation if leveled_up is True
          * show a short encouragement message from the sprite
    """
    xp_gained: int
    leveled_up: bool
    new_level: int
    message: str

    # You can also add:
    #   task_completed: bool
    #   task_title: str
    #   etc.
    # if you want richer UI later.


# =========================
#  TASK MANAGER
# =========================

class TaskManager:
    """
    In-memory manager for Tasks, Subtasks, and SpriteState.

    Responsibilities:
      - Create and store tasks and subtasks
      - Provide helper methods for:
          * listing tasks
          * picking a task for a given energy level
          * marking subtasks complete
      - When a subtask is completed:
          * update sprite XP, level, and stats
          * return a SpriteReward so the UI can show feedback

    Later, we'll extend this to:
      - load/save task and sprite state to disk
      - support templates and recurrence
    """

    # XP rules as simple class constants; easy to tweak.
    XP_PER_ENERGY = {
        EnergyLevel.LOW: 5,
        EnergyLevel.MEDIUM: 10,
        EnergyLevel.HIGH: 20,
    }
    TASK_COMPLETION_BONUS = 15  # extra XP when you finish an entire task

    def __init__(self) -> None:
        # Internal storage for tasks, keyed by task.id.
        self._tasks: Dict[int, Task] = {}

        # Simple in-memory ID counters.
        self._next_task_id: int = 1
        self._next_subtask_id: int = 1

        # The sprite state lives here; single companion for now.
        self.sprite: SpriteState = SpriteState()

    # ---------- ID helpers ----------

    def _generate_task_id(self) -> int:
        task_id = self._next_task_id
        self._next_task_id += 1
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

    def get_task(self, task_id: int) -> Optional[Task]:
        """Return a Task by ID, or None if it doesn't exist."""
        return self._tasks.get(task_id)

    def list_tasks(
        self,
        category: Optional[Category] = None,
        include_completed: bool = True,
    ) -> List[Task]:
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
            results = [t for t in results if t.category == category]

        if not include_completed:
            results = [t for t in results if not t.is_completed]

        # Sort by category label then title (just for nicer ordering).
        results.sort(key=lambda t: (t.category.value, t.title.lower()))
        return results

    def find_best_task_for_energy(
        self,
        energy: EnergyLevel,
        category: Optional[Category] = None,
    ) -> Optional[Task]:
        """
        Very simple "what should I do now?" helper.

        For now, the rule is:
          - Filter tasks by category (if provided) and not fully completed.
          - From those, pick the one with:
              * at least one visible subtask that isn't completed yet
              * smallest number of remaining visible subtasks (tiny wins first)

        You can replace this later with smarter logic
        (e.g., priority, due dates, streaks, etc.).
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

            if remaining == 0:
                continue  # nothing left to do at this energy level

            if best_task is None or remaining < best_remaining:
                best_task = task
                best_remaining = remaining

        return best_task

    # =========================
    #  SPRITE / XP LOGIC
    # =========================

    def _apply_xp(self, amount: int) -> SpriteReward:
        """
        Core function to add XP to the sprite and handle level-ups.

        Parameters:
          amount: how much XP to add (can be 0).

        Returns:
          SpriteReward with:
            - xp_gained
            - leveled_up flag
            - new_level
            - a placeholder message (we'll refine this higher up)
        """
        leveled_up = False
        self.sprite.xp += amount

        # Handle multiple level-ups if amount is large.
        while self.sprite.xp >= self.sprite.xp_for_next_level:
            self.sprite.xp -= self.sprite.xp_for_next_level
            self.sprite.level += 1
            leveled_up = True

            # Simple formula: next level requires 20% more XP.
            self.sprite.xp_for_next_level = int(self.sprite.xp_for_next_level * 1.2)

        # We'll set the message later in complete_subtask.
        return SpriteReward(
            xp_gained=amount,
            leveled_up=leveled_up,
            new_level=self.sprite.level,
            message="",  # placeholder
        )

    def _build_encouragement_message(
        self,
        subtask: Subtask,
        task: Task,
        energy: EnergyLevel,
        reward: SpriteReward,
        task_just_completed: bool,
    ) -> str:
        """
        Creates a short, friendly message from the sprite based on:
          - which subtask you completed
          - energy level
          - whether the whole task is now done
          - whether you leveled up
        """

        # Base tone varies by energy level.
        if energy == EnergyLevel.LOW:
            base = (
                f"Nice work! You tackled a low-energy step: '{subtask.title}'. "
                "Small wins absolutely count."
            )
        elif energy == EnergyLevel.MEDIUM:
            base = (
                f"Solid progress on '{task.title}' — you completed '{subtask.title}'. "
                "That medium-energy push adds up."
            )
        else:  # HIGH
            base = (
                f"Big push! You finished a high-energy step: '{subtask.title}'. "
                "That kind of effort really moves things forward."
            )

        # If the task just became fully completed, mention that.
        if task_just_completed:
            base += f" 🎉 And you fully completed '{task.title}'!"

        # If you leveled up, add a little celebration.
        if reward.leveled_up:
            base += f" 🌟 Level up! You're now level {reward.new_level}."

        # If no XP gained (e.g., double-click), tweak the message.
        if reward.xp_gained == 0:
            base = (
                f"'{subtask.title}' was already marked done, but it's okay to double-check. "
                "You've still got this. 💙"
            )

        return base

    # =========================
    #  MUTATION METHODS
    # =========================

    def complete_subtask(
        self,
        task_id: int,
        subtask_id: int,
        energy: Optional[EnergyLevel] = None,
    ) -> Optional[SpriteReward]:
        """
        Mark a specific subtask as complete AND apply XP to the sprite.

        Parameters:
          task_id: which task the subtask belongs to
          subtask_id: the ID of the subtask
          energy:
            - the energy level you're *currently* in (LOW/MEDIUM/HIGH)
            - if None, we'll assume the subtask's own energy level

        Returns:
          SpriteReward if the subtask was found.
          None if task or subtask not found.

        Notes:
          - If the subtask was already completed, we do NOT award XP again;
            we return a reward with xp_gained = 0 and a gentle message.
          - This is where you could also log timestamps, streaks, etc.
        """
        task = self.get_task(task_id)
        if task is None:
            return None

        # Track whether the task was already completed before this subtask.
        was_task_completed_before = task.is_completed

        target_subtask: Optional[Subtask] = None
        for s in task.subtasks:
            if s.id == subtask_id:
                target_subtask = s
                break

        if target_subtask is None:
            return None

        # If it's already complete, no XP; just return a gentle message.
        if target_subtask.completed:
            reward = SpriteReward(
                xp_gained=0,
                leveled_up=False,
                new_level=self.sprite.level,
                message=self._build_encouragement_message(
                    subtask=target_subtask,
                    task=task,
                    energy=energy or target_subtask.energy_level,
                    reward=SpriteReward(0, False, self.sprite.level, ""),
                    task_just_completed=False,
                ),
            )
            return reward

        # Mark it complete.
        target_subtask.completed = True
        self.sprite.total_subtasks_completed += 1

        # Determine XP based on the subtask's energy level.
        energy_level_for_xp = target_subtask.energy_level
        base_xp = self.XP_PER_ENERGY.get(energy_level_for_xp, 0)

        # Check if the task just became fully completed.
        now_task_completed = task.is_completed
        task_just_completed = (not was_task_completed_before) and now_task_completed

        bonus_xp = self.TASK_COMPLETION_BONUS if task_just_completed else 0
        total_xp = base_xp + bonus_xp

        # Apply XP to sprite and get a reward summary (without message yet).
        reward = self._apply_xp(total_xp)

        # If the task just completed, update sprite stats.
        if task_just_completed:
            self.sprite.total_tasks_completed += 1

        # Build a friendly message and attach it to the reward.
        effective_energy = energy or target_subtask.energy_level
        reward.message = self._build_encouragement_message(
            subtask=target_subtask,
            task=task,
            energy=effective_energy,
            reward=reward,
            task_just_completed=task_just_completed,
        )

        return reward

    def reset_subtask(self, task_id: int, subtask_id: int) -> bool:
        """
        Un-complete a subtask (in case you clicked it by accident).

        We do NOT remove XP or stats here (that would feel punishing
        and messy to track over time). This function simply affects
        the subtask's visual state / progress bar.

        Returns:
          True if the subtask was found and reset.
          False otherwise.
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

        python core_models_and_sprite.py

    It's a tiny sanity check showing how to:
      - create a "Clean the kitchen" task
      - see visible subtasks for LOW energy
      - complete one subtask and see:
          * updated task progress
          * sprite XP and level
          * encouragement message
    """
    manager = TaskManager()

    # Define your "Clean the kitchen" task with subtasks & energy levels.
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

    # Pretend you're currently at LOW energy.
    current_energy = EnergyLevel.LOW
    visible = kitchen_task.visible_subtasks_for_energy(current_energy)

    print(f"Current energy: {current_energy.name}")
    print("Visible subtasks:")
    for s in visible:
        print(f"  - [{'x' if s.completed else ' '}] {s.title}")

    # Complete the first visible subtask and see what the sprite says.
    if visible:
        first_subtask = visible[0]
        reward = manager.complete_subtask(
            task_id=kitchen_task.id,
            subtask_id=first_subtask.id,
            energy=current_energy,  # tell the system what mode YOU were in
        )

        print("\nAfter completing one subtask:")
        for s in kitchen_task.visible_subtasks_for_energy(current_energy):
            print(f"  - [{'x' if s.completed else ' '}] {s.title}")

        print(f"\nTask progress: {kitchen_task.completed_subtasks}/{kitchen_task.total_subtasks} "
              f"({kitchen_task.progress_ratio*100:.0f}%)")

        if reward:
            print("\nSprite reaction:")
            print(f"  XP gained: {reward.xp_gained}")
            print(f"  New level: {reward.new_level} "
                  f"(leveled up: {'yes' if reward.leveled_up else 'no'})")
            print(f"  Message: {reward.message}")

        print("\nSprite state summary:")
        print(f"  Total subtasks completed: {manager.sprite.total_subtasks_completed}")
        print(f"  Total tasks completed:    {manager.sprite.total_tasks_completed}")
        print(f"  Current XP: {manager.sprite.xp}/{manager.sprite.xp_for_next_level}")
        print(f"  Level: {manager.sprite.level}")
