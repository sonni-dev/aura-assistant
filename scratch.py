"""
widget_main.py

First desktop HUD widget for your energy-based task manager.

- Small always-on-top window with a glassy card.
- Energy selector (Low / Med / High).
- Shows ONE "best" task for that energy level.
- Lists visible subtasks as checkboxes.
- Completing a subtask:
    - Calls TaskManager.complete_subtask(...)
    - Updates progress bar
    - Updates sprite level/XP
    - Shows sprite's encouragement message

Depends on: core_models_and_sprite.py (same folder)
"""

import sys
from typing import Dict

from PySide6 import QtWidgets, QtCore, QtGui

from core_models_and_sprite import (
    TaskManager,
    EnergyLevel,
    Category,
    Task,
    Subtask,
)


class AuraTaskWidget(QtWidgets.QWidget):
    """
    Main widget window.

    - Handles UI only.
    - Calls TaskManager for all logic.
    """

    def __init__(self):
        super().__init__()

        # Backend brain: tasks + sprite XP/rewards
        self.manager = TaskManager()

        # Current energy level for the view
        self.current_energy: EnergyLevel = EnergyLevel.LOW

        # Task currently being displayed
        self.current_task: Task | None = None

        # Map each QCheckBox -> subtask.id
        self.checkbox_to_subtask_id: Dict[QtWidgets.QCheckBox, int] = {}

        # Demo data for now
        self._create_demo_tasks()

        # Window + UI
        self._init_window()
        self._init_ui()
        self._connect_signals()

        # Allow dragging by clicking anywhere (we use an event filter)
        self.installEventFilter(self)
        self._drag_pos: QtCore.QPoint | None = None

        # First render
        self.refresh_task_view()

    # ---------------------------
    # Setup helpers
    # ---------------------------

    def _init_window(self):
        """Configure the top-level window: flags, transparency, initial position."""
        self.setWindowFlags(
            QtCore.Qt.FramelessWindowHint
            | QtCore.Qt.WindowStaysOnTopHint
            | QtCore.Qt.Tool
        )

        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)

        self.resize(360, 320)

        screen = QtWidgets.QApplication.primaryScreen().availableGeometry()
        x = screen.right() - self.width() - 40
        y = screen.bottom() - self.height() - 60
        self.move(x, y)

    def _init_ui(self):
        """Build all UI widgets and layouts."""
        outer_layout = QtWidgets.QVBoxLayout(self)
        outer_layout.setContentsMargins(12, 12, 12, 12)

        # Glass card
        self.card = QtWidgets.QFrame()
        self.card.setObjectName("card")

        card_layout = QtWidgets.QVBoxLayout(self.card)
        card_layout.setContentsMargins(14, 12, 14, 12)
        card_layout.setSpacing(8)

        # --- Header: title + category ---
        self.title_label = QtWidgets.QLabel("No task")
        self.title_label.setObjectName("title_label")

        self.category_label = QtWidgets.QLabel("")
        self.category_label.setObjectName("category_label")

        header_layout = QtWidgets.QVBoxLayout()
        header_layout.addWidget(self.title_label)
        header_layout.addWidget(self.category_label)

        # --- Energy selector buttons ---
        energy_layout = QtWidgets.QHBoxLayout()
        energy_layout.setSpacing(6)

        self.low_btn = QtWidgets.QPushButton("Low")
        self.med_btn = QtWidgets.QPushButton("Med")
        self.high_btn = QtWidgets.QPushButton("High")

        for btn in (self.low_btn, self.med_btn, self.high_btn):
            btn.setCheckable(True)
            btn.setMinimumWidth(50)

        self.low_btn.setChecked(True)

        energy_layout.addWidget(self.low_btn)
        energy_layout.addWidget(self.med_btn)
        energy_layout.addWidget(self.high_btn)

        # --- Progress bar ---
        self.progress_bar = QtWidgets.QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setObjectName("progress_bar")

        # --- Subtasks area (scrollable) ---
        self.subtasks_container = QtWidgets.QWidget()
        self.subtasks_layout = QtWidgets.QVBoxLayout(self.subtasks_container)
        self.subtasks_layout.setContentsMargins(0, 0, 0, 0)
        self.subtasks_layout.setSpacing(4)

        self.subtasks_scroll = QtWidgets.QScrollArea()
        self.subtasks_scroll.setWidgetResizable(True)
        self.subtasks_scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.subtasks_scroll.setWidget(self.subtasks_container)
        self.subtasks_scroll.setObjectName("subtasks_scroll")

        # --- Sprite info ---
        sprite_layout = QtWidgets.QVBoxLayout()
        sprite_layout.setSpacing(2)

        self.sprite_level_label = QtWidgets.QLabel("Lvl 1")
        self.sprite_level_label.setObjectName("sprite_level_label")

        self.sprite_xp_label = QtWidgets.QLabel("XP 0/100")
        self.sprite_xp_label.setObjectName("sprite_xp_label")

        self.sprite_message_label = QtWidgets.QLabel("")
        self.sprite_message_label.setObjectName("sprite_message_label")
        self.sprite_message_label.setWordWrap(True)

        sprite_layout.addWidget(self.sprite_level_label)
        sprite_layout.addWidget(self.sprite_xp_label)
        sprite_layout.addWidget(self.sprite_message_label)

        # --- Assemble card ---
        card_layout.addLayout(header_layout)
        card_layout.addLayout(energy_layout)
        card_layout.addWidget(self.progress_bar)
        card_layout.addWidget(self.subtasks_scroll, stretch=1)
        card_layout.addLayout(sprite_layout)

        outer_layout.addWidget(self.card)

        # --- Styles (with stronger checkboxes) ---
        self.setStyleSheet("""
            QWidget {
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
                color: #f5f7ff;
                font-size: 11px;
            }
            #card {
                background-color: rgba(12, 18, 32, 220);
                border-radius: 16px;
                border: 1px solid rgba(255, 255, 255, 0.18);
            }
            #title_label {
                font-size: 14px;
                font-weight: 600;
                letter-spacing: 0.04em;
            }
            #category_label {
                font-size: 10px;
                text-transform: uppercase;
                color: rgba(200, 210, 255, 0.7);
            }
            QPushButton {
                border-radius: 999px;
                padding: 4px 10px;
                border: 1px solid rgba(255,255,255,0.25);
                background: rgba(255,255,255,0.05);
            }
            QPushButton:checked {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                            stop:0 #00f0ff, stop:1 #7b5cff);
                border: none;
                color: #050816;
                font-weight: 600;
            }
            QScrollArea {
                background: transparent;
            }
            QScrollArea > QWidget > QWidget {
                background: transparent;
            }
            QCheckBox {
                spacing: 6px;
            }
            /* Make the checkbox indicator more visible */
            QCheckBox::indicator {
                width: 14px;
                height: 14px;
                border-radius: 3px;
                border: 1px solid rgba(255, 255, 255, 0.7);
                background: transparent;
            }
            QCheckBox::indicator:checked {
                border: none;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                            stop:0 #00f0ff, stop:1 #7b5cff);
            }
            #progress_bar {
                border-radius: 999px;
                background: rgba(255,255,255,0.06);
            }
            #progress_bar::chunk {
                border-radius: 999px;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                            stop:0 #00f0ff, stop:1 #7b5cff);
            }
            #sprite_level_label, #sprite_xp_label {
                font-size: 10px;
                color: rgba(200, 210, 255, 0.85);
            }
            #sprite_message_label {
                font-size: 10px;
                color: rgba(220, 225, 255, 0.9);
            }
        """)

    def _connect_signals(self):
        """Wire up buttons to handlers."""
        self.low_btn.clicked.connect(lambda: self.set_energy(EnergyLevel.LOW))
        self.med_btn.clicked.connect(lambda: self.set_energy(EnergyLevel.MEDIUM))
        self.high_btn.clicked.connect(lambda: self.set_energy(EnergyLevel.HIGH))

    def _create_demo_tasks(self):
        """Create a couple of demo tasks for now."""
        self.manager.create_task(
            title="Clean the kitchen",
            category=Category.CLEANING,
            subtask_specs=[
                ("Load dishwasher", EnergyLevel.LOW),
                ("Wipe counters", EnergyLevel.LOW),
                ("Take out trash", EnergyLevel.LOW),
                ("Sweep floor", EnergyLevel.MEDIUM),
                ("Wipe down stove", EnergyLevel.MEDIUM),
                ("Unload dishwasher", EnergyLevel.HIGH),
                ("Mop floor", EnergyLevel.HIGH),
            ],
        )

        self.manager.create_task(
            title="Work on coding project",
            category=Category.CODING,
            subtask_specs=[
                ("Open project and review TODO list", EnergyLevel.LOW),
                ("Fix one tiny bug or refactor a small function", EnergyLevel.LOW),
                ("Write tests for new code", EnergyLevel.MEDIUM),
                ("Implement a new feature or module", EnergyLevel.HIGH),
            ],
        )

    # ---------------------------
    # Behavior
    # ---------------------------

    def set_energy(self, energy: EnergyLevel):
        """
        Update energy mode (Low / Med / High) and refresh view.
        """
        self.current_energy = energy

        self.low_btn.setChecked(energy == EnergyLevel.LOW)
        self.med_btn.setChecked(energy == EnergyLevel.MEDIUM)
        self.high_btn.setChecked(energy == EnergyLevel.HIGH)

        self.refresh_task_view()

    def refresh_task_view(self):
        """
        Show the best task for the current energy level:
        - Ask TaskManager for best task.
        - Update labels, progress.
        - Rebuild subtask list.
        - Refresh sprite labels.
        """
        self.current_task = self.manager.find_best_task_for_energy(self.current_energy)

        self._clear_subtasks()

        if self.current_task is None:
            self.title_label.setText("No tasks")
            self.category_label.setText("")
            self.progress_bar.setValue(0)
            self.sprite_message_label.setText(
                "You're all caught up for this energy level. ✨"
            )
        else:
            self.title_label.setText(self.current_task.title)
            self.category_label.setText(self.current_task.category.value)

            progress_percent = int(self.current_task.progress_ratio * 100)
            self.progress_bar.setValue(progress_percent)

            visible_subtasks = self.current_task.visible_subtasks_for_energy(self.current_energy)

            for subtask in visible_subtasks:
                checkbox = QtWidgets.QCheckBox(subtask.title)
                checkbox.setChecked(subtask.completed)

                # Track which Subtask this checkbox is for
                self.checkbox_to_subtask_id[checkbox] = subtask.id

                # Use cb=checkbox to capture the specific widget in the lambda
                checkbox.stateChanged.connect(
                    lambda state, cb=checkbox: self.on_subtask_checkbox_changed(cb, state)
                )

                self.subtasks_layout.addWidget(checkbox)

            # Keep checkboxes at top
            self.subtasks_layout.addStretch()

            # Clear message until you do something
            self.sprite_message_label.setText("")

        self._update_sprite_labels()

    def _clear_subtasks(self):
        """Remove all subtask checkboxes from the layout."""
        while self.subtasks_layout.count():
            item = self.subtasks_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.checkbox_to_subtask_id.clear()

    def _update_sprite_labels(self):
        """Refresh sprite level/XP display from TaskManager."""
        sprite = self.manager.sprite
        self.sprite_level_label.setText(f"Lvl {sprite.level}")
        self.sprite_xp_label.setText(f"XP {sprite.xp}/{sprite.xp_for_next_level}")

    # ---------------------------
    # Subtask checkbox handler
    # ---------------------------

    def on_subtask_checkbox_changed(self, checkbox: QtWidgets.QCheckBox, state: int):
        """
        Called whenever a checkbox is toggled.

        - If checked: complete subtask, gain XP, show message.
        - If unchecked: just reset the subtask (no XP removed).
        """
        if self.current_task is None:
            return

        subtask_id = self.checkbox_to_subtask_id.get(checkbox)
        if subtask_id is None:
            return

        is_checked = (state == QtCore.Qt.Checked)

        if is_checked:
            # Call TaskManager to apply logic + XP
            reward = self.manager.complete_subtask(
                task_id=self.current_task.id,
                subtask_id=subtask_id,
                energy=self.current_energy,
            )

            # Update UI related to sprite + progress
            self._update_sprite_labels()

            if reward is not None:
                # Show sprite encouragement
                self.sprite_message_label.setText(reward.message)

            # Update progress bar for this task
            progress_percent = int(self.current_task.progress_ratio * 100)
            self.progress_bar.setValue(progress_percent)

            # If this task is fully completed, auto-refresh to a new one
            if self.current_task.is_completed:
                self.refresh_task_view()

        else:
            # Un-complete the subtask (visual only, no XP removal)
            self.manager.reset_subtask(
                task_id=self.current_task.id,
                subtask_id=subtask_id,
            )
            if self.current_task is not None:
                progress_percent = int(self.current_task.progress_ratio * 100)
                self.progress_bar.setValue(progress_percent)

    # ---------------------------
    # Drag-to-move via eventFilter
    # ---------------------------

    def eventFilter(self, obj, event):
        """
        Global event filter for the widget and its children.

        This lets you drag the window by clicking *anywhere*, including on
        child widgets (labels, empty card area, etc.).

        We keep the handling light and always return False so the original
        widgets still get their events too (buttons, checkboxes still work).
        """
        if event.type() == QtCore.QEvent.MouseButtonPress and event.button() == QtCore.Qt.LeftButton:
            # Save starting global position of mouse
            self._drag_pos = event.globalPos()
        elif event.type() == QtCore.QEvent.MouseMove and event.buttons() & QtCore.Qt.LeftButton:
            if self._drag_pos is not None:
                # Compute delta and move window by that amount
                delta = event.globalPos() - self._drag_pos
                self.move(self.pos() + delta)
                self._drag_pos = event.globalPos()
        elif event.type() == QtCore.QEvent.MouseButtonRelease and event.button() == QtCore.Qt.LeftButton:
            self._drag_pos = None

        # Return False so normal processing still happens
        return super().eventFilter(obj, event)


def main():
    app = QtWidgets.QApplication(sys.argv)
    widget = AuraTaskWidget()
    widget.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
