import sys
from enum import Enum, auto
from dataclasses import dataclass, field
from typing import List

from PySide6 import QtWidgets, QtGui, QtCore


# ---------- Task / energy logic ----------

class EnergyLevel(Enum):
    LOW = auto()
    MEDIUM = auto()
    HIGH = auto()

@dataclass
class Task:
    id: int
    category: str
    title: str
    low_steps: List[str] = field(default_factory=list)
    med_steps: List[str] = field(default_factory=list)
    high_steps: List[str] = field(default_factory=list)

    def steps_for_energy(self, energy: EnergyLevel) -> List[str]:
        if energy == EnergyLevel.LOW:
            return self.low_steps
        if energy == EnergyLevel.MEDIUM:
            return self.low_steps + self.med_steps
        if energy == EnergyLevel.HIGH:
            return self.low_steps + self.med_steps + self.high_steps


def example_task():
    return Task(
        id=1,
        category="Cleaning",
        title="Clean the kitchen",
        low_steps=[
            "Load dishwasher",
            "Wipe counters",
            "Take out trash",
        ],
        med_steps=[
            "Sweep floor",
            "Wipe down stove",
        ],
        high_steps=[
            "Unload dishwasher",
            "Mop floor",
        ],
    )


# ---------- UI widget ----------

class TaskWidget(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()

        self.current_energy = EnergyLevel.LOW
        self.task = example_task()

        self.init_window()
        self.init_ui()
        self.update_steps()

    def init_window(self):
        # Always on top, no default title bar
        self.setWindowFlags(
            QtCore.Qt.FramelessWindowHint
            | QtCore.Qt.WindowStaysOnTopHint
            | QtCore.Qt.Tool
        )

        # Transparent window, we'll draw our own glass card
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)

        # Size and initial position
        self.resize(320, 220)

        # Move to bottom right-ish (you can tweak this)
        screen = QtWidgets.QApplication.primaryScreen().availableGeometry()
        x = screen.right() - self.width() - 30
        y = screen.bottom() - self.height() - 40
        self.move(x, y)

    def init_ui(self):
        outer_layout = QtWidgets.QVBoxLayout(self)
        outer_layout.setContentsMargins(12, 12, 12, 12)

        # Inner glass card
        self.card = QtWidgets.QFrame()
        self.card.setObjectName("card")
        card_layout = QtWidgets.QVBoxLayout(self.card)
        card_layout.setContentsMargins(14, 12, 14, 12)
        card_layout.setSpacing(8)

        # Title + category
        title_label = QtWidgets.QLabel(self.task.title)
        title_label.setObjectName("title")

        category_label = QtWidgets.QLabel(self.task.category)
        category_label.setObjectName("category")

        header_layout = QtWidgets.QVBoxLayout()
        header_layout.addWidget(title_label)
        header_layout.addWidget(category_label)

        # Energy buttons
        energy_layout = QtWidgets.QHBoxLayout()
        energy_layout.setSpacing(6)

        self.low_btn = QtWidgets.QPushButton("Low")
        self.med_btn = QtWidgets.QPushButton("Med")
        self.high_btn = QtWidgets.QPushButton("High")

        for btn in (self.low_btn, self.med_btn, self.high_btn):
            btn.setCheckable(True)
            btn.setMinimumWidth(50)

        self.low_btn.setChecked(True)

        self.low_btn.clicked.connect(lambda: self.set_energy(EnergyLevel.LOW))
        self.med_btn.clicked.connect(lambda: self.set_energy(EnergyLevel.MEDIUM))
        self.high_btn.clicked.connect(lambda: self.set_energy(EnergyLevel.HIGH))

        energy_layout.addWidget(self.low_btn)
        energy_layout.addWidget(self.med_btn)
        energy_layout.addWidget(self.high_btn)

        # Steps list
        self.steps_list = QtWidgets.QListWidget()
        self.steps_list.setObjectName("steps_list")

        # Add all to card
        card_layout.addLayout(header_layout)
        card_layout.addLayout(energy_layout)
        card_layout.addWidget(self.steps_list)

        outer_layout.addWidget(self.card)

        # Basic glassy style
        self.setStyleSheet("""
            QWidget {
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
                color: #f5f7ff;
                font-size: 11px;
            }
            #card {
                background-color: rgba(12, 18, 32, 200);
                border-radius: 16px;
                border: 1px solid rgba(255, 255, 255, 0.18);
            }
            #title {
                font-size: 14px;
                font-weight: 600;
                letter-spacing: 0.04em;
            }
            #category {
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
            #steps_list {
                background: transparent;
                border: none;
            }
            #steps_list::item {
                padding: 2px 0;
            }
        """)

    def set_energy(self, level: EnergyLevel):
        self.current_energy = level

        # Update button checked states
        self.low_btn.setChecked(level == EnergyLevel.LOW)
        self.med_btn.setChecked(level == EnergyLevel.MEDIUM)
        self.high_btn.setChecked(level == EnergyLevel.HIGH)

        self.update_steps()

    def update_steps(self):
        self.steps_list.clear()
        for step in self.task.steps_for_energy(self.current_energy):
            self.steps_list.addItem("• " + step)

    # Optional: drag window by grabbing anywhere
    def mousePressEvent(self, event: QtGui.QMouseEvent):
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint()

    def mouseMoveEvent(self, event: QtGui.QMouseEvent):
        if hasattr(self, "_drag_pos") and event.buttons() & QtCore.Qt.LeftButton:
            diff = event.globalPosition().toPoint() - self._drag_pos
            self.move(self.pos() + diff)
            self._drag_pos = event.globalPosition().toPoint()


def main():
    app = QtWidgets.QApplication(sys.argv)
    w = TaskWidget()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
