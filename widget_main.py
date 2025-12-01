"""
widget_main.py

First desktop HUD widget for energy-based task manager.

What this does:
- Creates a small always-on-top window with a glassy card.
- Lets you switch energy level (Low / Med / High).
- Shows ONE "best" task for that energy level.
- Lists that task's visible subtasks as checkboxes.
- When you tick a subtask:
    - It calls TaskManager.complete_subtask(...)
    - Updates progress
    - Updates sprite level/XP
    - Shows the sprite's encouragement message

This assumes:
    core_models_and_sprite.py is in the same folder.
"""

import sys
from typing import Dict

from PySide6 import QtWidgets, QtCore, QtGui

# Import backend "brain"
from core_w_sprite import (
    TaskManager,
    EnergyLevel,
    Category,
    Task,
    Subtask,
)

class AuraTaskWidget(QtWidgets.QWidget):
    """
    Main widget window.

    - Handles all UI (buttons, labels, checkboxes).
    - Talks to TaskManager when the user interacts.
    - Does NOT contain business logic itself; it just calls the manager.
    """

    def __init__(self):
        super().__init__()

        # Backend brain: tasks + sprite XP/rewards
        self.manager = TaskManager()

        # Currently selected energy level for the view
        self.current_energy: EnergyLevel = EnergyLevel.LOW

        # Task currently being displayed in widget
        self.current_task: Task | None = None

        # Keep track of checkbox widgets so we know which subtask they represent
        # key: QCheckBox -> value: Subtask id
        self.checkbox_to_subtask_id: Dict[QtWidgets.QCheckBox, int] = {}

        # Create some demo tasks for now (load real ones later)
        self._create_demo_tasks()

        # Set up window + UI
        self._init_window()
        self._init_ui()
        self._connect_signals()

        # Populate UI for first time
        self.refresh_task_view()
    

    # ---------------------------
    # Setup helpers
    # ---------------------------

    def _init_window(self):
        """Configure top-level window: size, flags, translucent background."""
        # Make it small, always on top, borderless widget-like window
        self.setWindowFlags(
            QtCore.Qt.FramelessWindowHint
            | QtCore.Qt.WindowStaysOnTopHint
            | QtCore.Qt.Tool
        )

        # Allow transparent background so we can draw glass card
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)

        # Set initial size
        self.resize(360, 320)

        # Move it near bottom-right of primary screen
        screen = QtWidgets.QApplication.primaryScreen().availableGeometry()
        x = screen.right() - self.width() - 40
        y = screen.bottom() - self.height() - 60
        self.move(x, y)

    def _init_ui(self):
        """Build all UI elements and layouts."""

        # Outer layout is on the transparent window itself
        outer_layout = QtWidgets.QVBoxLayout(self)
        outer_layout.setContentsMargins(12, 12, 12, 12)

        # "Card" is the rounded rectangle glass panel inside the window
        self.card = QtWidgets.QFrame()
        self.card.setObjectName("card")

        card_layout = QtWidgets.QVBoxLayout(self.card)
        card_layout.setContentsMargins(14, 12, 14, 12)
        card_layout.setSpacing(8)

        # --- Header: task title + category ---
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

        # Start in LOW mode by default
        self.low_btn.setChecked(True)

        energy_layout.addWidget(self.low_btn)
        energy_layout.addWidget(self.med_btn)
        energy_layout.addWidget(self.high_btn)

        # --- Progress bar for current task ---
        self.progress_bar = QtWidgets.QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setObjectName("progress_bar")

        # --- Subtask area ---
        # We'll add a vertical layout that holds checkboxes for subtasks
        self.subtasks_container = QtWidgets.QWidget()
        self.subtasks_layout = QtWidgets.QVBoxLayout(self.subtasks_container)
        self.subtasks_layout.setContentsMargins(0, 0, 0, 0)
        self.subtasks_layout.setSpacing(4)

        # Put the subtask container inside a scroll area in case there are many subtasks
        self.subtasks_scroll = QtWidgets.QScrollArea()
        self.subtasks_scroll.setWidgetResizable(True)
        self.subtasks_scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.subtasks_scroll.setWidget(self.subtasks_container)
        self.subtasks_scroll.setObjectName("subtasks_scroll")

        # --- Sprite info area (level, XP, message) ---
        sprite_layout = QtWidgets.QVBoxLayout()
        sprite_layout.setSpacing(2)

        self.sprite_level_label = QtWidgets.QLabel("Lvl 1")
        self.sprite_level_label.setObjectName("sprite_level_label")

        self.sprite_xp_label = QtWidgets.QLabel("XP 0/100")
        self.sprite_xp_label.setObjectName("sprite_xp_label")

        # Message from your sprite (multi-line text)
        self.sprite_message_label = QtWidgets.QLabel("")
        self.sprite_message_label.setObjectName("sprite_message_label")
        self.sprite_message_label.setWordWrap(True)

        sprite_layout.addWidget(self.sprite_level_label)
        sprite_layout.addWidget(self.sprite_xp_label)
        sprite_layout.addWidget(self.sprite_message_label)

        # --- Add all sections to card ---
        card_layout.addLayout(header_layout)
        card_layout.addLayout(energy_layout)
        card_layout.addWidget(self.progress_bar)
        card_layout.addWidget(self.subtasks_scroll, stretch=1)
        card_layout.addLayout(sprite_layout)

        outer_layout.addWidget(self.card)

        # --- Style: glassy dark HUD vibe ---
        self.setStyleSheet("""
            QWidget {
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
                color: #f5f7ff;
                font-size: 11px;
            }
            #card {
                background-color: rgba(12, 18, 32, 220); /* dark glass */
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