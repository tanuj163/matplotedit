"""
qt_viewer.py - Standalone PyQt desktop viewer/editor for .mpe files.
"""

from __future__ import annotations

import copy
import json
import math
import sys
import uuid
from pathlib import Path

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QAction, QKeySequence
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QScrollArea,
    QSplitter,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .renderer import draw_schema

DEFAULT_FONT_FAMILY = "Times New Roman"
DEFAULT_FONT_SIZE = 18
DISPLAY_DPI = 100
SYMBOL_CHOICES = [
    ("mu", "μ"),
    ("alpha", "α"),
    ("beta", "β"),
    ("gamma", "γ"),
    ("delta", "δ"),
    ("Delta", "Δ"),
    ("epsilon", "ε"),
    ("theta", "θ"),
    ("lambda", "λ"),
    ("pi", "π"),
    ("rho", "ρ"),
    ("sigma", "σ"),
    ("Sigma", "Σ"),
    ("phi", "φ"),
    ("omega", "ω"),
    ("Omega", "Ω"),
    ("degree", "°"),
    ("plus-minus", "±"),
    ("times", "×"),
    ("divide", "÷"),
    ("infinity", "∞"),
    ("angstrom", "Å"),
    ("squared", "²"),
    ("cubed", "³"),
]
SUPERSCRIPT_CHARS = str.maketrans(
    "0123456789+-=()nix",
    "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱˣ",
)
SUBSCRIPT_CHARS = str.maketrans(
    "0123456789+-=()aehijklmnoprstuvx",
    "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ",
)


class MatPlotEditWindow(QMainWindow):
    """Qt window for opening, editing, saving, and exporting .mpe files."""

    def __init__(self, schema=None, filepath=None):
        super().__init__()
        self.schema = copy.deepcopy(schema) if schema else _empty_schema()
        self.filepath = Path(filepath).resolve() if filepath else None
        self.selected_axis = 0
        self.selected_artist = None
        self.selected_text = None
        self._hover_annotation = None
        self._layout_pan_start = None
        self._text_drag = None
        self._legend_drag_candidate = None
        self._last_label_edit = None
        self.pan_figure_mode = False
        self.undo_stack = []
        self._is_restoring_history = False
        self._updating_layout_controls = False
        self._default_axes_positions = self._current_axes_positions()
        self.dirty = False

        self.figure = Figure(figsize=(8, 6), dpi=100)
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.toolbar = NavigationToolbar2QT(self.canvas, self)
        self.canvas.mpl_connect("motion_notify_event", self.on_hover)
        self.canvas.mpl_connect("button_press_event", self.on_click)
        self.canvas.mpl_connect("button_release_event", self.on_release)

        self.setWindowTitle(self._title())
        self.resize(1280, 820)
        self._build_actions()
        self._build_ui()
        self.refresh_all()
        self._fit_initial_window()

    def _title(self):
        name = self.filepath.name if self.filepath else "Untitled.mpe"
        mark = "*" if self.dirty else ""
        return f"{mark}{name} - MatPlotEdit desktop"

    def _build_actions(self):
        file_menu = self.menuBar().addMenu("&File")

        open_action = QAction("&Open...", self)
        open_action.setShortcut("Ctrl+O")
        open_action.triggered.connect(self.open_file)
        file_menu.addAction(open_action)

        save_action = QAction("&Save", self)
        save_action.setShortcut("Ctrl+S")
        save_action.triggered.connect(self.save_file)
        file_menu.addAction(save_action)

        save_as_action = QAction("Save &As...", self)
        save_as_action.setShortcut("Ctrl+Shift+S")
        save_as_action.triggered.connect(self.save_file_as)
        file_menu.addAction(save_as_action)

        file_menu.addSeparator()
        for label, ext in (("PNG", "png"), ("SVG", "svg"), ("PDF", "pdf")):
            action = QAction(f"Export {label}...", self)
            action.triggered.connect(lambda checked=False, e=ext: self.export_file(e))
            file_menu.addAction(action)

        file_menu.addSeparator()
        quit_action = QAction("E&xit", self)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        view_menu = self.menuBar().addMenu("&View")
        home_action = QAction("&Reset View", self)
        home_action.setShortcut("Ctrl+0")
        home_action.triggered.connect(self.toolbar.home)
        view_menu.addAction(home_action)

        back_action = QAction("Zoom &Back", self)
        back_action.setShortcut("Alt+Left")
        back_action.triggered.connect(self.toolbar.back)
        view_menu.addAction(back_action)

        forward_action = QAction("Zoom &Forward", self)
        forward_action.setShortcut("Alt+Right")
        forward_action.triggered.connect(self.toolbar.forward)
        view_menu.addAction(forward_action)

        self.undo_action = QAction("↶ Undo", self)
        self.undo_action.setShortcut("Ctrl+Z")
        self.undo_action.triggered.connect(self.undo)
        view_menu.addAction(self.undo_action)
        self.toolbar.addSeparator()
        self.toolbar.addAction(self.undo_action)

        self.pan_layout_action = QAction("Pan Figure &Layout", self)
        self.pan_layout_action.setCheckable(True)
        self.pan_layout_action.setShortcut("Ctrl+L")
        self.pan_layout_action.toggled.connect(self.set_pan_figure_mode)
        view_menu.addAction(self.pan_layout_action)

    def _build_ui(self):
        root = QSplitter(Qt.Orientation.Horizontal)
        root.setChildrenCollapsible(False)
        root.setHandleWidth(12)
        plot_wrap = QWidget()
        plot_wrap.setMinimumWidth(360)
        plot_layout = QVBoxLayout(plot_wrap)
        plot_layout.setContentsMargins(0, 0, 0, 0)
        plot_layout.addWidget(self.toolbar)
        self.canvas_area = QScrollArea()
        self.canvas_area.setWidgetResizable(False)
        self.canvas_area.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.canvas_area.setStyleSheet(_thick_scrollbar_style())
        self.canvas_area.setWidget(self.canvas)
        plot_layout.addWidget(self.canvas_area, 1)
        root.addWidget(plot_wrap)

        editor = self._build_editor()
        root.addWidget(editor)
        root.setCollapsible(0, False)
        root.setCollapsible(1, False)
        root.setStretchFactor(0, 4)
        root.setStretchFactor(1, 1)
        root.setSizes([1100, 500])
        self.setCentralWidget(root)
        self.statusBar().showMessage("Ready")

    def _build_editor(self):
        panel = QScrollArea()
        panel.setWidgetResizable(True)
        panel.setStyleSheet(_thick_scrollbar_style())
        body = QWidget()
        body.setMinimumWidth(340)
        layout = QVBoxLayout(body)

        self.editor_tabs = QTabWidget()
        self.editor_tabs.addTab(self._figure_tab(), "Figure")
        self.editor_tabs.addTab(self._axes_tab(), "Axes")
        self.editor_tabs.addTab(self._traces_tab(), "Traces")
        self.editor_tabs.addTab(self._text_tab(), "Text and Annotation")
        layout.addWidget(self.editor_tabs)
        layout.addStretch(1)

        panel.setWidget(body)
        panel.setMinimumWidth(360)
        return panel

    def _figure_tab(self):
        tab = QWidget()
        form = QFormLayout(tab)

        self.fig_title = QLineEdit()
        self.fig_title.editingFinished.connect(self.apply_figure)
        form.addRow("Title", self.fig_title)
        self.fig_title_font_family = QComboBox()
        self.fig_title_font_family.addItems(_font_names())
        self.fig_title_font_family.setCurrentText(DEFAULT_FONT_FAMILY)
        self.fig_title_font_size = _int_spin(6, 72)
        self.fig_title_font_size.setValue(DEFAULT_FONT_SIZE)
        self.fig_title_x = _spin(-1, 2, 0.01)
        self.fig_title_y = _spin(-1, 2, 0.01)
        self.fig_title_x.setValue(0.5)
        self.fig_title_y.setValue(0.98)
        for widget in (self.fig_title_font_family, self.fig_title_font_size, self.fig_title_x, self.fig_title_y):
            signal = getattr(widget, "currentTextChanged", None)
            if signal:
                signal.connect(self.apply_figure)
            signal = getattr(widget, "valueChanged", None)
            if signal:
                signal.connect(self.apply_figure)
        form.addRow(
            _control_grid(
                [
                    ("Title font", self.fig_title_font_family),
                    ("Title size", self.fig_title_font_size),
                    ("Title X", self.fig_title_x),
                    ("Title Y", self.fig_title_y),
                ],
                columns=2,
            )
        )
        self.figure_axis_select = QComboBox()
        self.figure_axis_select.currentIndexChanged.connect(self.select_axis)
        form.addRow("Active plot", self.figure_axis_select)
        self.active_plot_label = QLabel("No plot selected")
        self.active_plot_label.setStyleSheet("font-weight: 600; color: #225;")
        form.addRow("", self.active_plot_label)

        self.fig_width = _spin(1, 40, 0.25)
        self.fig_height = _spin(1, 40, 0.25)
        self.fig_dpi = _int_spin(40, 600)
        self.canvas_padding = _spin(0, 5, 0.05)
        self.fig_width_slider = _slider(10, 400)
        self.fig_height_slider = _slider(10, 400)
        self.fig_dpi_slider = _slider(40, 600)
        self.fig_width.valueChanged.connect(self.apply_figure)
        self.fig_height.valueChanged.connect(self.apply_figure)
        self.fig_dpi.valueChanged.connect(self.apply_figure)
        self.canvas_padding.valueChanged.connect(self.apply_figure)
        self.fig_width_slider.valueChanged.connect(lambda v: self.fig_width.setValue(v / 10))
        self.fig_height_slider.valueChanged.connect(lambda v: self.fig_height.setValue(v / 10))
        self.fig_dpi_slider.valueChanged.connect(self.fig_dpi.setValue)
        form.addRow(_section_label("Figure Size"), QLabel(""))
        form.addRow("Width (in)", self.fig_width)
        form.addRow("", self.fig_width_slider)
        form.addRow("Height (in)", self.fig_height)
        form.addRow("", self.fig_height_slider)
        form.addRow("DPI", self.fig_dpi)
        form.addRow("", self.fig_dpi_slider)
        form.addRow("Canvas padding (in)", self.canvas_padding)

        self.fig_bg = QPushButton("Choose...")
        self.fig_bg.clicked.connect(self.choose_figure_color)
        form.addRow("Canvas background", self.fig_bg)

        form.addRow(_section_label("Selected Plot Box"), QLabel(""))
        self.plot_left = _spin(-0.5, 1.5, 0.01)
        self.plot_bottom = _spin(-0.5, 1.5, 0.01)
        self.plot_width = _spin(0.01, 2.0, 0.01)
        self.plot_height = _spin(0.01, 2.0, 0.01)
        self.plot_left_slider = _slider(-50, 150)
        self.plot_bottom_slider = _slider(-50, 150)
        self.plot_width_slider = _slider(1, 200)
        self.plot_height_slider = _slider(1, 200)
        for spin in (self.plot_left, self.plot_bottom, self.plot_width, self.plot_height):
            spin.valueChanged.connect(self.apply_figure)
        self.plot_left_slider.valueChanged.connect(lambda v: self.plot_left.setValue(v / 100))
        self.plot_bottom_slider.valueChanged.connect(lambda v: self.plot_bottom.setValue(v / 100))
        self.plot_width_slider.valueChanged.connect(lambda v: self.plot_width.setValue(v / 100))
        self.plot_height_slider.valueChanged.connect(lambda v: self.plot_height.setValue(v / 100))
        self.plot_bg = QPushButton("Choose...")
        self.plot_bg.clicked.connect(self.choose_plot_color)
        form.addRow("Plot left", self.plot_left)
        form.addRow("", self.plot_left_slider)
        form.addRow("Plot bottom", self.plot_bottom)
        form.addRow("", self.plot_bottom_slider)
        form.addRow("Plot width", self.plot_width)
        form.addRow("", self.plot_width_slider)
        form.addRow("Plot height", self.plot_height)
        form.addRow("", self.plot_height_slider)
        form.addRow("Plot background", self.plot_bg)

        form.addRow(_section_label("Layout"), QLabel(""))
        self.layout_rows = _int_spin(1, 20)
        self.layout_cols = _int_spin(1, 20)
        self.layout_hgap = _spin(0, 0.5, 0.01)
        self.layout_vgap = _spin(0, 0.5, 0.01)
        self.layout_left = _spin(0, 0.8, 0.01)
        self.layout_right = _spin(0.2, 1.0, 0.01)
        self.layout_bottom = _spin(0, 0.8, 0.01)
        self.layout_top = _spin(0.2, 1.0, 0.01)
        self.layout_rows.setValue(1)
        self.layout_cols.setValue(1)
        self.layout_hgap.setValue(0.08)
        self.layout_vgap.setValue(0.08)
        self.layout_left.setValue(0.12)
        self.layout_right.setValue(0.95)
        self.layout_bottom.setValue(0.12)
        self.layout_top.setValue(0.90)
        self.layout_rows.valueChanged.connect(self._layout_rows_changed)
        self.layout_cols.valueChanged.connect(self._layout_cols_changed)
        for widget in (
            self.layout_hgap,
            self.layout_vgap,
            self.layout_left,
            self.layout_right,
            self.layout_bottom,
            self.layout_top,
        ):
            widget.valueChanged.connect(lambda _value=None: self.apply_axes_grid_layout(live=True))
        form.addRow(
            _control_grid(
                [
                    ("Rows", self.layout_rows),
                    ("Columns", self.layout_cols),
                    ("H gap", self.layout_hgap),
                    ("V gap", self.layout_vgap),
                    ("Left", self.layout_left),
                    ("Right", self.layout_right),
                    ("Bottom", self.layout_bottom),
                    ("Top", self.layout_top),
                ],
                columns=2,
            )
        )
        form.addRow(
            _button_grid(
                [
                    ("↶ Undo", self.undo),
                    ("Restore default", self.restore_default_layout),
                    ("Apply grid", self.apply_axes_grid_layout),
                    ("Align left", lambda: self.align_axes("left")),
                    ("Align right", lambda: self.align_axes("right")),
                    ("Align top", lambda: self.align_axes("top")),
                    ("Align bottom", lambda: self.align_axes("bottom")),
                    ("Equal widths", lambda: self.equal_axes_size("width")),
                    ("Equal heights", lambda: self.equal_axes_size("height")),
                    ("Distribute vertical", self.distribute_axes_vertical),
                    ("Distribute horizontal", self.distribute_axes_horizontal),
                    ("Snap to grid", self.snap_axes_to_grid),
                ],
                columns=3,
            )
        )

        return tab

    def _axes_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        self.axis_select = QComboBox()
        self.axis_select.currentIndexChanged.connect(self.select_axis)
        layout.addWidget(self.axis_select)

        form = QFormLayout()
        form.addRow(_section_label("Labels"), QLabel(""))
        self.ax_title = QLineEdit()
        self.ax_xlabel = QLineEdit()
        self.ax_ylabel = QLineEdit()
        for edit in (self.ax_title, self.ax_xlabel, self.ax_ylabel):
            edit.editingFinished.connect(self.apply_axes)
            edit.installEventFilter(self)
        form.addRow("Title", self.ax_title)
        form.addRow("X label", self.ax_xlabel)
        form.addRow("Y label", self.ax_ylabel)
        self.label_symbol = QComboBox()
        for name, symbol in SYMBOL_CHOICES:
            self.label_symbol.addItem(f"{symbol}  {name}", symbol)
        self.insert_label_symbol_button = QPushButton("Insert symbol")
        self.insert_label_symbol_button.clicked.connect(self.insert_label_symbol)
        symbol_row = QHBoxLayout()
        symbol_row.addWidget(self.label_symbol, 1)
        symbol_row.addWidget(self.insert_label_symbol_button)
        form.addRow("Symbols", symbol_row)
        self.label_superscript_button = QPushButton("Superscript")
        self.label_subscript_button = QPushButton("Subscript")
        self.label_superscript_button.clicked.connect(lambda: self.insert_label_script("sup"))
        self.label_subscript_button.clicked.connect(lambda: self.insert_label_script("sub"))
        script_row = QHBoxLayout()
        script_row.addWidget(self.label_superscript_button)
        script_row.addWidget(self.label_subscript_button)
        form.addRow("Script", script_row)
        self.xlabel_x = _spin(-2, 2, 0.01)
        self.xlabel_y = _spin(-2, 2, 0.01)
        self.ylabel_x = _spin(-2, 2, 0.01)
        self.ylabel_y = _spin(-2, 2, 0.01)
        for spin in (self.xlabel_x, self.xlabel_y, self.ylabel_x, self.ylabel_y):
            spin.valueChanged.connect(self.apply_axes)
        form.addRow(_section_label("Label Position"), QLabel(""))
        form.addRow(
            _control_grid(
                [
                    ("X label X", self.xlabel_x),
                    ("X label Y", self.xlabel_y),
                    ("Y label X", self.ylabel_x),
                    ("Y label Y", self.ylabel_y),
                ],
                columns=2,
            )
        )

        form.addRow(_section_label("Limits"), QLabel(""))
        self.xmin = _spin(-1e12, 1e12, 0.1)
        self.xmax = _spin(-1e12, 1e12, 0.1)
        self.ymin = _spin(-1e12, 1e12, 0.1)
        self.ymax = _spin(-1e12, 1e12, 0.1)
        for spin in (self.xmin, self.xmax, self.ymin, self.ymax):
            spin.valueChanged.connect(self.apply_axes)
        form.addRow(
            _control_grid(
                [
                    ("X min", self.xmin),
                    ("X max", self.xmax),
                    ("Y min", self.ymin),
                    ("Y max", self.ymax),
                ],
                columns=2,
            )
        )

        form.addRow(_section_label("Ticks"), QLabel(""))
        self.xticks_edit = QLineEdit()
        self.yticks_edit = QLineEdit()
        self.xticks_edit.setPlaceholderText("0, 2, 4, 6")
        self.yticks_edit.setPlaceholderText("0, 50, 100")
        self.xticks_edit.editingFinished.connect(self.apply_axes)
        self.yticks_edit.editingFinished.connect(self.apply_axes)
        form.addRow("X ticks", self.xticks_edit)
        form.addRow("Y ticks", self.yticks_edit)

        form.addRow(_section_label("Scale"), QLabel(""))
        self.xscale = QComboBox()
        self.yscale = QComboBox()
        self.xscale.addItems(["linear", "log"])
        self.yscale.addItems(["linear", "log"])
        self.xscale.currentTextChanged.connect(self.apply_axes)
        self.yscale.currentTextChanged.connect(self.apply_axes)
        form.addRow("X scale", self.xscale)
        form.addRow("Y scale", self.yscale)

        form.addRow(_section_label("Fonts"), QLabel(""))
        self.font_family = QComboBox()
        self.font_family.addItems(_font_names())
        self.font_size = _int_spin(6, 48)
        self.title_size = _int_spin(6, 64)
        self.label_size = _int_spin(6, 48)
        self.font_family.setCurrentText(DEFAULT_FONT_FAMILY)
        self.font_size.setValue(DEFAULT_FONT_SIZE)
        self.title_size.setValue(DEFAULT_FONT_SIZE)
        self.label_size.setValue(DEFAULT_FONT_SIZE)
        self.font_family.currentTextChanged.connect(self.apply_axes)
        self.font_size.valueChanged.connect(self.apply_axes)
        self.title_size.valueChanged.connect(self.apply_axes)
        self.label_size.valueChanged.connect(self.apply_axes)
        form.addRow(
            _control_grid(
                [
                    ("Font family", self.font_family),
                    ("Tick size", self.font_size),
                    ("Title size", self.title_size),
                    ("Label size", self.label_size),
                ],
                columns=2,
            )
        )

        form.addRow(_section_label("Grid"), QLabel(""))
        self.grid = QCheckBox("Major grid")
        self.minor_grid = QCheckBox("Minor grid")
        self.grid_alpha = _spin(0, 1, 0.05)
        self.grid_width = _spin(0.1, 8, 0.1)
        self.grid_style = QComboBox()
        self.grid_style.addItems(["-", "--", ":", "-.", "none"])
        self.grid_color = QPushButton("#b0b0b0")
        self.grid_color.clicked.connect(lambda: self.choose_grid_color(False))
        self.minor_grid_alpha = _spin(0, 1, 0.05)
        self.minor_grid_width = _spin(0.1, 8, 0.1)
        self.minor_grid_style = QComboBox()
        self.minor_grid_style.addItems([":", "--", "-.", "-", "none"])
        self.minor_grid_color = QPushButton("#d0d0d0")
        self.minor_grid_color.clicked.connect(lambda: self.choose_grid_color(True))
        for widget in (
            self.grid,
            self.minor_grid,
            self.grid_alpha,
            self.grid_width,
            self.grid_style,
            self.minor_grid_alpha,
            self.minor_grid_width,
            self.minor_grid_style,
        ):
            signal = getattr(widget, "stateChanged", None)
            if signal:
                signal.connect(self.apply_axes)
            signal = getattr(widget, "valueChanged", None)
            if signal:
                signal.connect(self.apply_axes)
            signal = getattr(widget, "currentTextChanged", None)
            if signal:
                signal.connect(self.apply_axes)
        grid_toggle_row = QHBoxLayout()
        grid_toggle_row.addWidget(self.grid)
        grid_toggle_row.addWidget(self.minor_grid)
        form.addRow("", grid_toggle_row)
        form.addRow(
            _control_grid(
                [
                    ("Major color", self.grid_color),
                    ("Major alpha", self.grid_alpha),
                    ("Major style", self.grid_style),
                    ("Major width", self.grid_width),
                    ("Minor color", self.minor_grid_color),
                    ("Minor alpha", self.minor_grid_alpha),
                    ("Minor style", self.minor_grid_style),
                    ("Minor width", self.minor_grid_width),
                ],
                columns=2,
            )
        )

        form.addRow(_section_label("Legend"), QLabel(""))
        self.legend_visible = QCheckBox("Show legend")
        self.legend_frame = QCheckBox("Legend frame")
        self.legend_title = QLineEdit()
        self.legend_font_family = QComboBox()
        self.legend_font_family.addItems(_font_names())
        self.legend_font_size = _int_spin(6, 48)
        self.legend_font_family.setCurrentText(DEFAULT_FONT_FAMILY)
        self.legend_font_size.setValue(DEFAULT_FONT_SIZE)
        self.legend_loc = QComboBox()
        self.legend_loc.addItems(
            [
                "best",
                "upper right",
                "upper left",
                "lower left",
                "lower right",
                "right",
                "center left",
                "center right",
                "lower center",
                "upper center",
                "center",
            ]
        )
        self.legend_x = _spin(-1, 2, 0.02)
        self.legend_y = _spin(-1, 2, 0.02)
        self.legend_orientation = QComboBox()
        self.legend_orientation.addItems(["vertical", "horizontal"])
        self.legend_marker_gap = _spin(0, 5, 0.05)
        self.legend_marker_gap.setValue(0.8)
        self.legend_code_location = QPushButton("Use Code Location")
        self.legend_code_location.clicked.connect(self.reset_legend_to_code)
        for widget in (
            self.legend_visible,
            self.legend_frame,
            self.legend_title,
            self.legend_font_family,
            self.legend_font_size,
            self.legend_loc,
            self.legend_x,
            self.legend_y,
            self.legend_orientation,
            self.legend_marker_gap,
        ):
            signal = getattr(widget, "editingFinished", None)
            if signal:
                signal.connect(self.apply_axes)
            signal = getattr(widget, "currentTextChanged", None)
            if signal:
                signal.connect(self.apply_axes)
            signal = getattr(widget, "valueChanged", None)
            if signal:
                signal.connect(self.apply_axes)
            signal = getattr(widget, "stateChanged", None)
            if signal:
                signal.connect(self.apply_axes)

        legend_toggle_row = QHBoxLayout()
        legend_toggle_row.addWidget(self.legend_visible)
        legend_toggle_row.addWidget(self.legend_frame)
        form.addRow("Legend", legend_toggle_row)
        form.addRow("Legend title", self.legend_title)
        form.addRow(
            _control_grid(
                [
                    ("Font", self.legend_font_family),
                    ("Font size", self.legend_font_size),
                    ("Location", self.legend_loc),
                    ("Direction", self.legend_orientation),
                    ("X", self.legend_x),
                    ("Y", self.legend_y),
                    ("Marker gap", self.legend_marker_gap),
                    ("Code location", self.legend_code_location),
                ],
                columns=2,
            )
        )

        layout.addLayout(form)
        self.data_readout = QLabel("Hover or click a point")
        self.data_readout.setWordWrap(True)
        self.data_readout.setStyleSheet("padding: 8px; border: 1px solid #bbb;")
        layout.addWidget(self.data_readout)
        layout.addStretch(1)
        return tab

    def _text_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        self.text_list = QListWidget()
        self.text_list.currentItemChanged.connect(self.select_text)
        self.text_list.itemDoubleClicked.connect(lambda _item: self.delete_text())
        delete_shortcut = QAction("Delete selected text or annotation", self.text_list)
        delete_shortcut.setShortcut(QKeySequence.StandardKey.Delete)
        delete_shortcut.triggered.connect(self.delete_text)
        self.text_list.addAction(delete_shortcut)
        layout.addWidget(self.text_list)
        list_actions = QHBoxLayout()
        delete_top_btn = QPushButton("Delete Selected")
        delete_top_btn.clicked.connect(self.delete_text)
        list_actions.addStretch(1)
        list_actions.addWidget(delete_top_btn)
        layout.addLayout(list_actions)

        form = QFormLayout()
        self.text_value = QLineEdit()
        self.text_x = _spin(-1e12, 1e12, 0.1)
        self.text_y = _spin(-1e12, 1e12, 0.1)
        self.text_font_family = QComboBox()
        self.text_font_family.addItems(_font_names())
        self.text_font_size = _int_spin(6, 72)
        self.text_font_family.setCurrentText(DEFAULT_FONT_FAMILY)
        self.text_font_size.setValue(DEFAULT_FONT_SIZE)
        self.text_rotation = _spin(-360, 360, 1)
        self.text_color = QPushButton("#000000")
        self.text_color.clicked.connect(self.choose_text_color)
        self.text_visible = QCheckBox("Visible")
        self.text_visible.setChecked(True)
        for widget in (self.text_value, self.text_x, self.text_y, self.text_font_family, self.text_font_size, self.text_rotation, self.text_visible):
            signal = getattr(widget, "editingFinished", None)
            if signal:
                signal.connect(self.apply_text)
            signal = getattr(widget, "valueChanged", None)
            if signal:
                signal.connect(self.apply_text)
            signal = getattr(widget, "currentTextChanged", None)
            if signal:
                signal.connect(self.apply_text)
            signal = getattr(widget, "stateChanged", None)
            if signal:
                signal.connect(self.apply_text)
        form.addRow(_section_label("Text Content"), QLabel(""))
        form.addRow("Text", self.text_value)
        form.addRow("", self.text_visible)
        form.addRow(_section_label("Text Position"), QLabel(""))
        form.addRow(
            _control_grid(
                [
                    ("X", self.text_x),
                    ("Y", self.text_y),
                    ("Rotation", self.text_rotation),
                    ("Color", self.text_color),
                ],
                columns=2,
            )
        )
        form.addRow(_section_label("Text Font"), QLabel(""))
        form.addRow(
            _control_grid(
                [
                    ("Font", self.text_font_family),
                    ("Font size", self.text_font_size),
                ],
                columns=2,
            )
        )
        form.addRow(_section_label("Annotation"), QLabel(""))
        self.annotation_text = QLineEdit()
        self.annotation_head_x = _spin(-1e12, 1e12, 0.1)
        self.annotation_head_y = _spin(-1e12, 1e12, 0.1)
        self.annotation_tail_x = _spin(-1e12, 1e12, 0.1)
        self.annotation_tail_y = _spin(-1e12, 1e12, 0.1)
        self.annotation_head_style = QComboBox()
        self.annotation_tail_style = QComboBox()
        for combo in (self.annotation_head_style, self.annotation_tail_style):
            combo.addItems(["none", "arrow", "triangle arrow", "filled triangle", "simple arrow", "fancy arrow", "wedge", "dot", "circle", "square", "bar"])
        self.annotation_head_style.setCurrentText("arrow")
        self.annotation_tail_style.setCurrentText("none")
        self.annotation_line_style = QComboBox()
        self.annotation_line_style.addItems(["-", "--", "-.", ":", "none"])
        self.annotation_line_width = _spin(0.1, 20, 0.25)
        self.annotation_head_size = _spin(1, 40, 0.5)
        self.annotation_tail_size = _spin(1, 40, 0.5)
        self.annotation_font_family = QComboBox()
        self.annotation_font_family.addItems(_font_names())
        self.annotation_font_size = _int_spin(6, 72)
        self.annotation_line_width.setValue(1.5)
        self.annotation_head_size.setValue(7)
        self.annotation_tail_size.setValue(7)
        self.annotation_font_family.setCurrentText(DEFAULT_FONT_FAMILY)
        self.annotation_font_size.setValue(DEFAULT_FONT_SIZE)
        self.annotation_color = QPushButton("#000000")
        self.annotation_color.clicked.connect(self.choose_annotation_color)
        self.annotation_visible = QCheckBox("Annotation visible")
        self.annotation_visible.setChecked(True)
        for widget in (
            self.annotation_text,
            self.annotation_head_x,
            self.annotation_head_y,
            self.annotation_tail_x,
            self.annotation_tail_y,
            self.annotation_head_style,
            self.annotation_tail_style,
            self.annotation_line_style,
            self.annotation_line_width,
            self.annotation_head_size,
            self.annotation_tail_size,
            self.annotation_font_family,
            self.annotation_font_size,
            self.annotation_visible,
        ):
            signal = getattr(widget, "editingFinished", None)
            if signal:
                signal.connect(self.apply_annotation)
            signal = getattr(widget, "valueChanged", None)
            if signal:
                signal.connect(self.apply_annotation)
            signal = getattr(widget, "currentTextChanged", None)
            if signal:
                signal.connect(self.apply_annotation)
            signal = getattr(widget, "stateChanged", None)
            if signal:
                signal.connect(self.apply_annotation)
        form.addRow("Annotation text", self.annotation_text)
        form.addRow("", self.annotation_visible)
        form.addRow(
            _control_grid(
                [
                    ("Head X", self.annotation_head_x),
                    ("Head Y", self.annotation_head_y),
                    ("Tail X", self.annotation_tail_x),
                    ("Tail Y", self.annotation_tail_y),
                    ("Head type", self.annotation_head_style),
                    ("Tail type", self.annotation_tail_style),
                    ("Line style", self.annotation_line_style),
                    ("Line width", self.annotation_line_width),
                    ("Head size", self.annotation_head_size),
                    ("Tail size", self.annotation_tail_size),
                    ("Font", self.annotation_font_family),
                    ("Font size", self.annotation_font_size),
                    ("Color", self.annotation_color),
                ],
                columns=2,
            )
        )
        layout.addLayout(form)

        buttons = QHBoxLayout()
        add_btn = QPushButton("Add Text")
        add_btn.clicked.connect(self.add_text)
        add_annotation_btn = QPushButton("Add Annotation")
        add_annotation_btn.clicked.connect(self.add_annotation)
        delete_btn = QPushButton("Delete Selected")
        delete_btn.clicked.connect(self.delete_text)
        buttons.addWidget(add_btn)
        buttons.addWidget(add_annotation_btn)
        buttons.addWidget(delete_btn)
        layout.addLayout(buttons)
        layout.addStretch(1)
        return tab

    def _traces_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        self.trace_list = QListWidget()
        self.trace_list.currentItemChanged.connect(self.select_trace)
        layout.addWidget(self.trace_list)

        form = QFormLayout()
        self.trace_label = QLineEdit()
        self.trace_label.editingFinished.connect(self.apply_trace)
        self.trace_color = QPushButton("Choose...")
        self.trace_color.clicked.connect(self.choose_trace_color)
        self.trace_width = _spin(0.1, 20, 0.25)
        self.trace_alpha = _spin(0, 1, 0.05)
        self.trace_zorder = _spin(0, 999, 1)
        self.trace_zorder.setDecimals(0)
        self.trace_visible = QCheckBox("Visible")
        self.line_style = QComboBox()
        self.line_style.addItems(["-", "--", "-.", ":", "solid", "dashed", "dashdot", "dotted", "None"])
        self.draw_style = QComboBox()
        self.draw_style.addItems(["default", "steps", "steps-pre", "steps-mid", "steps-post"])
        self.line_capstyle = QComboBox()
        self.line_capstyle.addItems(["butt", "projecting", "round"])
        self.line_joinstyle = QComboBox()
        self.line_joinstyle.addItems(["miter", "round", "bevel"])
        self.bar_edge = QPushButton("Choose...")
        self.bar_edge.clicked.connect(lambda: self.choose_bar_color("edge"))
        self.bar_hatch = QComboBox()
        self.bar_hatch.addItems(["", "/", "\\", "|", "-", "+", "x", "o", "O", ".", "*"])
        self.marker_style = QComboBox()
        self.marker_style.addItems(["", "o", "s", "^", "v", "<", ">", "D", "d", "+", "x", "*", ".", ",", "p", "h", "H", "1", "2", "3", "4", "|", "_", "None"])
        self.marker_size = _spin(0, 40, 0.5)
        self.marker_face = QPushButton("Choose...")
        self.marker_edge = QPushButton("Choose...")
        self.marker_edge_width = _spin(0, 10, 0.25)
        self.marker_alpha = _spin(0, 1, 0.05)
        self.trace_width.valueChanged.connect(self.apply_trace)
        self.trace_alpha.valueChanged.connect(self.apply_trace)
        self.trace_zorder.valueChanged.connect(self.apply_trace)
        self.trace_visible.stateChanged.connect(self.apply_trace)
        self.line_style.currentTextChanged.connect(self.apply_trace)
        self.draw_style.currentTextChanged.connect(self.apply_trace)
        self.line_capstyle.currentTextChanged.connect(self.apply_trace)
        self.line_joinstyle.currentTextChanged.connect(self.apply_trace)
        self.bar_hatch.currentTextChanged.connect(self.apply_trace)
        self.marker_style.currentTextChanged.connect(self.apply_trace)
        self.marker_size.valueChanged.connect(self.apply_trace)
        self.marker_edge_width.valueChanged.connect(self.apply_trace)
        self.marker_alpha.valueChanged.connect(self.apply_trace)
        self.marker_face.clicked.connect(lambda: self.choose_marker_color("face"))
        self.marker_edge.clicked.connect(lambda: self.choose_marker_color("edge"))
        form.addRow(_section_label("Trace"), QLabel(""))
        form.addRow("Label", self.trace_label)
        form.addRow("", self.trace_visible)
        form.addRow(
            _control_grid(
                [
                    ("Color", self.trace_color),
                    ("Alpha", self.trace_alpha),
                    ("Layer Order", self.trace_zorder),
                    ("Line style", self.line_style),
                    ("Draw style", self.draw_style),
                    ("Line width", self.trace_width),
                    ("Line cap", self.line_capstyle),
                    ("Line join", self.line_joinstyle),
                ],
                columns=2,
            )
        )
        form.addRow(_section_label("Bars / Patches"), QLabel(""))
        form.addRow(
            _control_grid(
                [
                    ("Bar edge color", self.bar_edge),
                    ("Bar hatch", self.bar_hatch),
                ],
                columns=2,
            )
        )
        form.addRow(_section_label("Markers"), QLabel(""))
        form.addRow(
            _control_grid(
                [
                    ("Marker type", self.marker_style),
                    ("Marker size", self.marker_size),
                    ("Marker fill", self.marker_face),
                    ("Marker edge", self.marker_edge),
                    ("Edge width", self.marker_edge_width),
                    ("Marker alpha", self.marker_alpha),
                ],
                columns=2,
            )
        )
        layout.addLayout(form)
        layout.addStretch(1)
        return tab

    def refresh_all(self):
        self._render()
        self.populate_figure()
        self.populate_axes_list()
        self.populate_trace_list()
        self.populate_text_list()

    def _render(self, sync_interactive=True):
        self._hover_annotation = None
        self._ensure_text_ids()
        self._ensure_legend_defaults()
        self._ensure_font_defaults()
        self._ensure_trace_layer_defaults()
        draw_schema(self.schema, self.figure, display_dpi=DISPLAY_DPI)
        self._sync_canvas_size_to_figure()
        self.canvas.draw()
        self.setWindowTitle(self._title())

    def _sync_canvas_size_to_figure(self):
        fig = self.schema.get("figure") or {}
        width = float(fig.get("width_inches") or self.figure.get_figwidth() or 8)
        height = float(fig.get("height_inches") or self.figure.get_figheight() or 6)
        dpi = DISPLAY_DPI
        padding = max(0, float(fig.get("canvas_padding_inches") or 0))
        pixel_width = max(120, min(int(round((width + 2 * padding) * dpi)), 5000))
        pixel_height = max(120, min(int(round((height + 2 * padding) * dpi)), 5000))
        self.canvas.setFixedSize(pixel_width, pixel_height)
        self.canvas.updateGeometry()

    def _fit_initial_window(self):
        screen = QApplication.primaryScreen()
        if not screen:
            self.resize(1500, 920)
            return
        available = screen.availableGeometry()
        target_width = min(max(1500, int(available.width() * 0.88)), available.width())
        target_height = min(max(920, int(available.height() * 0.88)), available.height())
        self.resize(target_width, target_height)
        self.move(
            available.x() + max((available.width() - target_width) // 2, 0),
            available.y() + max((available.height() - target_height) // 2, 0),
        )

    def _mark_dirty(self):
        self.dirty = True
        self.setWindowTitle(self._title())

    def _current_axes_positions(self):
        return [list(ax.get("position") or [0.125, 0.11, 0.775, 0.77]) for ax in self.schema.get("axes") or []]

    def _push_undo(self, label="Edit"):
        if self._is_restoring_history:
            return
        self.undo_stack.append(
            {
                "label": label,
                "schema": copy.deepcopy(self.schema),
                "selected_axis": self.selected_axis,
                "selected_artist": self.selected_artist,
                "selected_text": self.selected_text,
                "dirty": self.dirty,
            }
        )
        if len(self.undo_stack) > 100:
            self.undo_stack.pop(0)

    def undo(self):
        if not self.undo_stack:
            self.statusBar().showMessage("Nothing to undo", 2000)
            return
        state = self.undo_stack.pop()
        self._is_restoring_history = True
        try:
            self.schema = copy.deepcopy(state["schema"])
            self.selected_axis = min(state["selected_axis"], max(len(self.schema.get("axes") or []) - 1, 0))
            self.selected_artist = state["selected_artist"]
            self.selected_text = state["selected_text"]
            self.dirty = True if self.undo_stack else state["dirty"]
            self.refresh_all()
        finally:
            self._is_restoring_history = False
        self.statusBar().showMessage(f"Undid {state['label']}", 2500)

    def populate_figure(self):
        fig = self.schema.setdefault("figure", {})
        _blocked(self.fig_title, lambda: self.fig_title.setText(fig.get("title") or ""))
        _blocked(self.fig_title_font_family, lambda: self.fig_title_font_family.setCurrentText(fig.get("fontfamily") or DEFAULT_FONT_FAMILY))
        _blocked(self.fig_title_font_size, lambda: self.fig_title_font_size.setValue(int(fig.get("fontsize") or DEFAULT_FONT_SIZE)))
        _blocked(self.fig_title_x, lambda: self.fig_title_x.setValue(float(fig.get("title_x", 0.5))))
        _blocked(self.fig_title_y, lambda: self.fig_title_y.setValue(float(fig.get("title_y", 0.98))))
        _blocked(self.fig_width, lambda: self.fig_width.setValue(float(fig.get("width_inches") or 8)))
        _blocked(self.fig_height, lambda: self.fig_height.setValue(float(fig.get("height_inches") or 6)))
        _blocked(self.fig_dpi, lambda: self.fig_dpi.setValue(int(fig.get("dpi") or 100)))
        _blocked(self.canvas_padding, lambda: self.canvas_padding.setValue(float(fig.get("canvas_padding_inches", 0.75))))
        _blocked(self.fig_width_slider, lambda: self.fig_width_slider.setValue(int(round(float(fig.get("width_inches") or 8) * 10))))
        _blocked(self.fig_height_slider, lambda: self.fig_height_slider.setValue(int(round(float(fig.get("height_inches") or 6) * 10))))
        _blocked(self.fig_dpi_slider, lambda: self.fig_dpi_slider.setValue(int(fig.get("dpi") or 100)))
        axes = self.schema.get("axes") or []
        if axes:
            idx = min(self.selected_axis, len(axes) - 1)
            ax = axes[idx]
            self.active_plot_label.setText(self._axis_label(idx))
            pos = ax.get("position") or [0.125, 0.11, 0.775, 0.77]
            _blocked(self.plot_left, lambda: self.plot_left.setValue(float(pos[0])))
            _blocked(self.plot_bottom, lambda: self.plot_bottom.setValue(float(pos[1])))
            _blocked(self.plot_width, lambda: self.plot_width.setValue(float(pos[2])))
            _blocked(self.plot_height, lambda: self.plot_height.setValue(float(pos[3])))
            _blocked(self.plot_left_slider, lambda: self.plot_left_slider.setValue(int(round(float(pos[0]) * 100))))
            _blocked(self.plot_bottom_slider, lambda: self.plot_bottom_slider.setValue(int(round(float(pos[1]) * 100))))
            _blocked(self.plot_width_slider, lambda: self.plot_width_slider.setValue(int(round(float(pos[2]) * 100))))
            _blocked(self.plot_height_slider, lambda: self.plot_height_slider.setValue(int(round(float(pos[3]) * 100))))
            self.plot_bg.setText(ax.get("facecolor") or "Choose...")
            layout = _layout_metrics(axes)
            self._updating_layout_controls = True
            try:
                _blocked(self.layout_rows, lambda: self.layout_rows.setValue(layout["rows"]))
                _blocked(self.layout_cols, lambda: self.layout_cols.setValue(layout["cols"]))
                _blocked(self.layout_hgap, lambda: self.layout_hgap.setValue(layout["hgap"]))
                _blocked(self.layout_vgap, lambda: self.layout_vgap.setValue(layout["vgap"]))
                _blocked(self.layout_left, lambda: self.layout_left.setValue(layout["left"]))
                _blocked(self.layout_right, lambda: self.layout_right.setValue(layout["right"]))
                _blocked(self.layout_bottom, lambda: self.layout_bottom.setValue(layout["bottom"]))
                _blocked(self.layout_top, lambda: self.layout_top.setValue(layout["top"]))
            finally:
                self._updating_layout_controls = False
        else:
            self.active_plot_label.setText("No plot selected")

    def populate_axes_list(self):
        _blocked(self.axis_select, self.axis_select.clear)
        _blocked(self.figure_axis_select, self.figure_axis_select.clear)
        for i, _ax in enumerate(self.schema.get("axes") or []):
            label = self._axis_label(i)
            self.axis_select.addItem(label)
            self.figure_axis_select.addItem(label)
        if self.schema.get("axes"):
            idx = min(self.selected_axis, len(self.schema["axes"]) - 1)
            self.axis_select.setCurrentIndex(idx)
            self.figure_axis_select.setCurrentIndex(idx)
            self.populate_axes()
            self.populate_figure()

    def populate_axes(self):
        axes = self.schema.get("axes") or []
        if not axes:
            return
        ax = axes[self.selected_axis]
        _blocked(self.ax_title, lambda: self.ax_title.setText((ax.get("title") or {}).get("text") or ""))
        _blocked(self.ax_xlabel, lambda: self.ax_xlabel.setText((ax.get("xlabel") or {}).get("text") or ""))
        _blocked(self.ax_ylabel, lambda: self.ax_ylabel.setText((ax.get("ylabel") or {}).get("text") or ""))
        xlabel = ax.get("xlabel") or {}
        ylabel = ax.get("ylabel") or {}
        _blocked(self.xlabel_x, lambda: self.xlabel_x.setValue(float(xlabel.get("x") if xlabel.get("x") is not None else 0.5)))
        _blocked(self.xlabel_y, lambda: self.xlabel_y.setValue(float(xlabel.get("y") if xlabel.get("y") is not None else -0.14)))
        _blocked(self.ylabel_x, lambda: self.ylabel_x.setValue(float(ylabel.get("x") if ylabel.get("x") is not None else -0.14)))
        _blocked(self.ylabel_y, lambda: self.ylabel_y.setValue(float(ylabel.get("y") if ylabel.get("y") is not None else 0.5)))
        _blocked(self.xmin, lambda: self.xmin.setValue(float((ax.get("xlim") or [0, 1])[0])))
        _blocked(self.xmax, lambda: self.xmax.setValue(float((ax.get("xlim") or [0, 1])[1])))
        _blocked(self.ymin, lambda: self.ymin.setValue(float((ax.get("ylim") or [0, 1])[0])))
        _blocked(self.ymax, lambda: self.ymax.setValue(float((ax.get("ylim") or [0, 1])[1])))
        _blocked(self.xticks_edit, lambda: self.xticks_edit.setText(_format_numbers(ax.get("xticks"))))
        _blocked(self.yticks_edit, lambda: self.yticks_edit.setText(_format_numbers(ax.get("yticks"))))
        _blocked(self.xscale, lambda: self.xscale.setCurrentText(ax.get("xscale") or "linear"))
        _blocked(self.yscale, lambda: self.yscale.setCurrentText(ax.get("yscale") or "linear"))
        grid = ax.get("grid") or {}
        _blocked(self.grid, lambda: self.grid.setChecked(bool(grid.get("major", ax.get("grid_major_x") or ax.get("grid_major_y")))))
        _blocked(self.minor_grid, lambda: self.minor_grid.setChecked(bool(grid.get("minor", False))))
        _blocked(self.grid_alpha, lambda: self.grid_alpha.setValue(float(grid.get("alpha", 1.0))))
        _blocked(self.grid_width, lambda: self.grid_width.setValue(float(grid.get("linewidth", 0.8))))
        _blocked(self.grid_style, lambda: self.grid_style.setCurrentText(grid.get("linestyle") or "-"))
        _blocked(self.minor_grid_alpha, lambda: self.minor_grid_alpha.setValue(float(grid.get("minor_alpha", 0.4))))
        _blocked(self.minor_grid_width, lambda: self.minor_grid_width.setValue(float(grid.get("minor_linewidth", 0.5))))
        _blocked(self.minor_grid_style, lambda: self.minor_grid_style.setCurrentText(grid.get("minor_linestyle") or ":"))
        self.grid_color.setText(grid.get("color") or "#b0b0b0")
        self.minor_grid_color.setText(grid.get("minor_color") or "#d0d0d0")
        self._update_grid_control_enabled()
        axis_font = ax.get("font") or {}
        title_font = (ax.get("title") or {}).get("font") or {}
        xlabel_font = (ax.get("xlabel") or {}).get("font") or {}
        _blocked(self.font_family, lambda: self.font_family.setCurrentText(axis_font.get("family") or DEFAULT_FONT_FAMILY))
        _blocked(self.font_size, lambda: self.font_size.setValue(int(axis_font.get("size") or DEFAULT_FONT_SIZE)))
        _blocked(self.title_size, lambda: self.title_size.setValue(int(title_font.get("size") or axis_font.get("size") or DEFAULT_FONT_SIZE)))
        _blocked(self.label_size, lambda: self.label_size.setValue(int(xlabel_font.get("size") or axis_font.get("size") or DEFAULT_FONT_SIZE)))
        legend = ax.get("legend") or {}
        bbox = _clamp_legend_bbox(legend.get("bbox_to_anchor") or [0.98, 0.98])
        _blocked(self.legend_visible, lambda: self.legend_visible.setChecked(bool(legend.get("visible", False))))
        _blocked(self.legend_frame, lambda: self.legend_frame.setChecked(bool(legend.get("frameon", True))))
        _blocked(self.legend_title, lambda: self.legend_title.setText(legend.get("title") or ""))
        _blocked(self.legend_font_family, lambda: self.legend_font_family.setCurrentText(legend.get("fontfamily") or axis_font.get("family") or DEFAULT_FONT_FAMILY))
        _blocked(self.legend_font_size, lambda: self.legend_font_size.setValue(int(legend.get("fontsize") or axis_font.get("size") or DEFAULT_FONT_SIZE)))
        _blocked(self.legend_loc, lambda: self.legend_loc.setCurrentText(_legend_loc_name(legend.get("loc", "best"))))
        _blocked(self.legend_x, lambda: self.legend_x.setValue(float(bbox[0])))
        _blocked(self.legend_y, lambda: self.legend_y.setValue(float(bbox[1])))
        _blocked(self.legend_orientation, lambda: self.legend_orientation.setCurrentText(legend.get("orientation") or "vertical"))
        _blocked(self.legend_marker_gap, lambda: self.legend_marker_gap.setValue(float(legend.get("handletextpad", 0.8))))

    def populate_trace_list(self):
        _blocked(self.trace_list, self.trace_list.clear)
        for ax_i, ax in enumerate(self.schema.get("axes") or []):
            for art_i, artist in enumerate(ax.get("artists") or []):
                if artist.get("type") in ("text", "annotation"):
                    continue
                label = artist.get("label") or f"{artist.get('type', 'trace')} {art_i + 1}"
                item = QListWidgetItem(f"A{ax_i + 1}: {label} [{artist.get('type', '?')}]")
                item.setData(Qt.ItemDataRole.UserRole, (ax_i, art_i))
                self.trace_list.addItem(item)

    def populate_text_list(self):
        _blocked(self.text_list, self.text_list.clear)
        for ax_i, ax in enumerate(self.schema.get("axes") or []):
            for art_i, artist in enumerate(ax.get("artists") or []):
                if artist.get("type") not in ("text", "annotation"):
                    continue
                kind = "Annotation" if artist.get("type") == "annotation" else "Text"
                label = artist.get("text") or kind
                item = QListWidgetItem(f"A{ax_i + 1}: {kind}: {label[:34]}")
                item.setData(Qt.ItemDataRole.UserRole, (ax_i, art_i))
                self.text_list.addItem(item)

    def select_axis(self, index):
        if index < 0:
            return
        self.selected_axis = index
        _blocked(self.axis_select, lambda: self.axis_select.setCurrentIndex(index))
        _blocked(self.figure_axis_select, lambda: self.figure_axis_select.setCurrentIndex(index))
        self.populate_axes()
        self.populate_figure()

    def select_trace(self, current, previous=None):
        if current is None:
            self.selected_artist = None
            return
        self.selected_artist = current.data(Qt.ItemDataRole.UserRole)
        artist = self._artist()
        if not artist:
            return
        _blocked(self.trace_label, lambda: self.trace_label.setText(artist.get("label") or ""))
        color = _artist_color(artist)
        self.trace_color.setText(color or "Choose...")
        _blocked(self.trace_width, lambda: self.trace_width.setValue(float(artist.get("linewidth") or 1.5)))
        _blocked(self.trace_alpha, lambda: self.trace_alpha.setValue(float(artist.get("alpha", 1.0))))
        self._configure_layer_order_control(*self.selected_artist)
        _blocked(self.trace_visible, lambda: self.trace_visible.setChecked(artist.get("visible", True)))
        _blocked(self.line_style, lambda: self.line_style.setCurrentText(artist.get("linestyle") or "-"))
        _blocked(self.draw_style, lambda: self.draw_style.setCurrentText(artist.get("drawstyle") or "default"))
        _blocked(self.line_capstyle, lambda: self.line_capstyle.setCurrentText(artist.get("solid_capstyle") or artist.get("dash_capstyle") or "butt"))
        _blocked(self.line_joinstyle, lambda: self.line_joinstyle.setCurrentText(artist.get("solid_joinstyle") or artist.get("dash_joinstyle") or "miter"))
        _blocked(self.bar_hatch, lambda: self.bar_hatch.setCurrentText(artist.get("hatch") or ""))
        self.bar_edge.setText(_bar_edge_color(artist) or "Choose...")
        if artist.get("type") == "line":
            _blocked(self.marker_style, lambda: self.marker_style.setCurrentText(artist.get("marker") or ""))
            _blocked(self.marker_size, lambda: self.marker_size.setValue(float(artist.get("markersize") or 0)))
            self.marker_face.setText(artist.get("markerfacecolor") or artist.get("color") or "Choose...")
            self.marker_edge.setText(artist.get("markeredgecolor") or artist.get("color") or "Choose...")
            _blocked(self.marker_edge_width, lambda: self.marker_edge_width.setValue(float(artist.get("markeredgewidth") or 1)))
            _blocked(self.marker_alpha, lambda: self.marker_alpha.setValue(float(artist.get("alpha", 1.0))))
        elif artist.get("type") == "scatter":
            sizes = artist.get("sizes") or [36]
            facecolors = artist.get("facecolors") or ["#1f77b4"]
            edgecolors = artist.get("edgecolors") or ["none"]
            linewidths = artist.get("linewidths") or [1]
            _blocked(self.marker_style, lambda: self.marker_style.setCurrentText(artist.get("marker") or "o"))
            _blocked(self.marker_size, lambda: self.marker_size.setValue(math.sqrt(float(sizes[0])) if sizes else 6))
            self.marker_face.setText(facecolors[0] if facecolors else "Choose...")
            self.marker_edge.setText(edgecolors[0] if edgecolors else "Choose...")
            _blocked(self.marker_edge_width, lambda: self.marker_edge_width.setValue(float(linewidths[0]) if linewidths else 1))
            _blocked(self.marker_alpha, lambda: self.marker_alpha.setValue(float(artist.get("alpha", 1.0))))

    def select_text(self, current, previous=None):
        if current is None:
            self.selected_text = None
            return
        self.selected_text = current.data(Qt.ItemDataRole.UserRole)
        artist = self._text_or_annotation_artist()
        if not artist:
            return
        if artist.get("type") == "text":
            font = artist.get("font") or {}
            _blocked(self.text_value, lambda: self.text_value.setText(artist.get("text") or ""))
            _blocked(self.text_x, lambda: self.text_x.setValue(float(artist.get("x") or 0)))
            _blocked(self.text_y, lambda: self.text_y.setValue(float(artist.get("y") or 0)))
            _blocked(self.text_font_family, lambda: self.text_font_family.setCurrentText(font.get("family") or DEFAULT_FONT_FAMILY))
            _blocked(self.text_font_size, lambda: self.text_font_size.setValue(int(font.get("size") or DEFAULT_FONT_SIZE)))
            _blocked(self.text_rotation, lambda: self.text_rotation.setValue(float(artist.get("rotation") or 0)))
            _blocked(self.text_visible, lambda: self.text_visible.setChecked(artist.get("visible", True)))
            self.text_color.setText(artist.get("color") or font.get("color") or "#000000")
        elif artist.get("type") == "annotation":
            xy = artist.get("xy") or [0, 0]
            xytext = artist.get("xytext") or xy
            arrowprops = artist.get("arrowprops") or {}
            _blocked(self.annotation_text, lambda: self.annotation_text.setText(artist.get("text") or ""))
            _blocked(self.annotation_head_x, lambda: self.annotation_head_x.setValue(float(xy[0])))
            _blocked(self.annotation_head_y, lambda: self.annotation_head_y.setValue(float(xy[1])))
            _blocked(self.annotation_tail_x, lambda: self.annotation_tail_x.setValue(float(xytext[0])))
            _blocked(self.annotation_tail_y, lambda: self.annotation_tail_y.setValue(float(xytext[1])))
            _blocked(self.annotation_head_style, lambda: self.annotation_head_style.setCurrentText(_annotation_endpoint_from_props(arrowprops, "head")))
            _blocked(self.annotation_tail_style, lambda: self.annotation_tail_style.setCurrentText(_annotation_endpoint_from_props(arrowprops, "tail")))
            _blocked(self.annotation_line_style, lambda: self.annotation_line_style.setCurrentText(arrowprops.get("linestyle") or "-"))
            _blocked(self.annotation_line_width, lambda: self.annotation_line_width.setValue(float(arrowprops.get("linewidth", 1.5))))
            _blocked(self.annotation_head_size, lambda: self.annotation_head_size.setValue(float(arrowprops.get("head_size", arrowprops.get("endpoint_size", 7)))))
            _blocked(self.annotation_tail_size, lambda: self.annotation_tail_size.setValue(float(arrowprops.get("tail_size", arrowprops.get("endpoint_size", 7)))))
            font = artist.get("font") or {}
            _blocked(self.annotation_font_family, lambda: self.annotation_font_family.setCurrentText(font.get("family") or DEFAULT_FONT_FAMILY))
            _blocked(self.annotation_font_size, lambda: self.annotation_font_size.setValue(int(font.get("size") or DEFAULT_FONT_SIZE)))
            _blocked(self.annotation_visible, lambda: self.annotation_visible.setChecked(artist.get("visible", True)))
            self.annotation_color.setText(artist.get("color") or arrowprops.get("color") or "#000000")

    def apply_figure(self):
        self._push_undo("figure edit")
        fig = self.schema.setdefault("figure", {})
        fig["title"] = self.fig_title.text()
        fig["fontfamily"] = self.fig_title_font_family.currentText() or DEFAULT_FONT_FAMILY
        fig["fontsize"] = self.fig_title_font_size.value()
        fig["title_x"] = self.fig_title_x.value()
        fig["title_y"] = self.fig_title_y.value()
        fig["width_inches"] = self.fig_width.value()
        fig["height_inches"] = self.fig_height.value()
        fig["dpi"] = self.fig_dpi.value()
        fig["canvas_padding_inches"] = self.canvas_padding.value()
        axes = self.schema.get("axes") or []
        if axes:
            ax = axes[min(self.selected_axis, len(axes) - 1)]
            ax["position"] = [
                self.plot_left.value(),
                self.plot_bottom.value(),
                self.plot_width.value(),
                self.plot_height.value(),
            ]
            if self.plot_bg.text() != "Choose...":
                ax["facecolor"] = self.plot_bg.text()
        _blocked(self.fig_width_slider, lambda: self.fig_width_slider.setValue(int(round(self.fig_width.value() * 10))))
        _blocked(self.fig_height_slider, lambda: self.fig_height_slider.setValue(int(round(self.fig_height.value() * 10))))
        _blocked(self.fig_dpi_slider, lambda: self.fig_dpi_slider.setValue(self.fig_dpi.value()))
        _blocked(self.plot_left_slider, lambda: self.plot_left_slider.setValue(int(round(self.plot_left.value() * 100))))
        _blocked(self.plot_bottom_slider, lambda: self.plot_bottom_slider.setValue(int(round(self.plot_bottom.value() * 100))))
        _blocked(self.plot_width_slider, lambda: self.plot_width_slider.setValue(int(round(self.plot_width.value() * 100))))
        _blocked(self.plot_height_slider, lambda: self.plot_height_slider.setValue(int(round(self.plot_height.value() * 100))))
        self._mark_dirty()
        self._render()

    def apply_axes(self):
        axes = self.schema.get("axes") or []
        if not axes:
            return
        ax = axes[self.selected_axis]
        ax.setdefault("title", {}).setdefault("font", {})
        ax.setdefault("xlabel", {}).setdefault("font", {})
        ax.setdefault("ylabel", {}).setdefault("font", {})
        ax.setdefault("font", {})
        previous_legend = dict(ax.get("legend") or {})
        ax["title"]["text"] = self.ax_title.text()
        ax["xlabel"]["text"] = self.ax_xlabel.text()
        ax["ylabel"]["text"] = self.ax_ylabel.text()
        ax["xlabel"]["x"] = self.xlabel_x.value()
        ax["xlabel"]["y"] = self.xlabel_y.value()
        ax["ylabel"]["x"] = self.ylabel_x.value()
        ax["ylabel"]["y"] = self.ylabel_y.value()
        ax["font"]["family"] = self.font_family.currentText()
        ax["font"]["size"] = self.font_size.value()
        ax["title"]["font"]["family"] = self.font_family.currentText()
        ax["title"]["font"]["size"] = self.title_size.value()
        ax["xlabel"]["font"]["family"] = self.font_family.currentText()
        ax["xlabel"]["font"]["size"] = self.label_size.value()
        ax["ylabel"]["font"]["family"] = self.font_family.currentText()
        ax["ylabel"]["font"]["size"] = self.label_size.value()
        ax["xlim"] = [self.xmin.value(), self.xmax.value()]
        ax["ylim"] = [self.ymin.value(), self.ymax.value()]
        ax["xticks"] = _parse_numbers(self.xticks_edit.text())
        ax["yticks"] = _parse_numbers(self.yticks_edit.text())
        ax["xscale"] = self.xscale.currentText()
        ax["yscale"] = self.yscale.currentText()
        ax["grid_major_x"] = self.grid.isChecked()
        ax["grid_major_y"] = self.grid.isChecked()
        ax["grid"] = {
            "major": self.grid.isChecked(),
            "minor": self.minor_grid.isChecked(),
            "color": self.grid_color.text(),
            "alpha": self.grid_alpha.value(),
            "linestyle": self.grid_style.currentText(),
            "linewidth": self.grid_width.value(),
            "minor_color": self.minor_grid_color.text(),
            "minor_alpha": self.minor_grid_alpha.value(),
            "minor_linestyle": self.minor_grid_style.currentText(),
            "minor_linewidth": self.minor_grid_width.value(),
        }
        self._update_grid_control_enabled()
        legend = ax.setdefault("legend", {})
        self._ensure_one_legend_default(legend)
        legend["visible"] = self.legend_visible.isChecked()
        legend["frameon"] = self.legend_frame.isChecked()
        legend["title"] = self.legend_title.text()
        legend["fontfamily"] = self.legend_font_family.currentText()
        legend["fontsize"] = self.legend_font_size.value()
        legend["orientation"] = self.legend_orientation.currentText()
        legend["handletextpad"] = self.legend_marker_gap.value()
        legend["ncol"] = 1 if legend["orientation"] == "vertical" else max(1, self._legend_item_count(ax))
        new_loc = self.legend_loc.currentText()
        old_loc = _legend_loc_name(previous_legend.get("loc", "best"))
        legend["loc"] = new_loc
        if new_loc != old_loc:
            legend["mode"] = "location"
            if new_loc == "best":
                legend["bbox_to_anchor"] = None
                _blocked(self.legend_x, lambda: self.legend_x.setValue(0.98))
                _blocked(self.legend_y, lambda: self.legend_y.setValue(0.98))
            else:
                anchor = _legend_anchor_for_loc(new_loc)
                legend["bbox_to_anchor"] = [anchor[0], anchor[1], 0, 0]
                _blocked(self.legend_x, lambda: self.legend_x.setValue(anchor[0]))
                _blocked(self.legend_y, lambda: self.legend_y.setValue(anchor[1]))
        else:
            if new_loc == "best":
                legend["bbox_to_anchor"] = None
                if previous_legend.get("mode") != "code":
                    legend["mode"] = "location"
                _blocked(self.legend_x, lambda: self.legend_x.setValue(0.98))
                _blocked(self.legend_y, lambda: self.legend_y.setValue(0.98))
            else:
                x, y = _clamp_anchor(self.legend_x.value(), self.legend_y.value())
                old_bbox = previous_legend.get("bbox_to_anchor") or []
                if len(old_bbox) >= 2 and (abs(float(old_bbox[0]) - x) > 1e-9 or abs(float(old_bbox[1]) - y) > 1e-9):
                    legend["mode"] = "manual"
                legend["bbox_to_anchor"] = [x, y, 0, 0]
                _blocked(self.legend_x, lambda: self.legend_x.setValue(x))
                _blocked(self.legend_y, lambda: self.legend_y.setValue(y))
        self._mark_dirty()
        self._render(sync_interactive=False)

    def apply_trace(self):
        artist = self._artist()
        if not artist:
            return
        artist["label"] = self.trace_label.text()
        artist["alpha"] = self.trace_alpha.value()
        layer_order = int(self.trace_zorder.value())
        artist["visible"] = self.trace_visible.isChecked()
        if artist.get("type") == "line":
            artist["linewidth"] = self.trace_width.value()
            artist["linestyle"] = _line_style_from_ui(self.line_style.currentText())
            artist["drawstyle"] = self.draw_style.currentText()
            artist["solid_capstyle"] = self.line_capstyle.currentText()
            artist["dash_capstyle"] = self.line_capstyle.currentText()
            artist["solid_joinstyle"] = self.line_joinstyle.currentText()
            artist["dash_joinstyle"] = self.line_joinstyle.currentText()
            artist["marker"] = self.marker_style.currentText()
            artist["markersize"] = self.marker_size.value()
            artist["markerfacecolor"] = self.marker_face.text()
            artist["markeredgecolor"] = self.marker_edge.text()
            artist["markeredgewidth"] = self.marker_edge_width.value()
            artist["alpha"] = self.marker_alpha.value()
        elif artist.get("type") == "scatter":
            size = self.marker_size.value()
            n = len(artist.get("xdata") or [])
            artist["marker"] = self.marker_style.currentText() or "o"
            artist["sizes"] = [size * size] * max(n, 1)
            artist["facecolors"] = [self.marker_face.text()]
            artist["edgecolors"] = [self.marker_edge.text()]
            artist["linewidths"] = [self.marker_edge_width.value()]
            artist["alpha"] = self.marker_alpha.value()
        elif artist.get("type") == "bar":
            artist["hatch"] = self.bar_hatch.currentText()
            for bar in artist.get("bars") or []:
                bar["edgecolor"] = self.bar_edge.text()
                bar["linewidth"] = self.trace_width.value()
                bar["alpha"] = self.trace_alpha.value()
                bar["hatch"] = self.bar_hatch.currentText()
                bar["zorder"] = layer_order
        self._set_trace_layer_order(self.selected_artist[0], self.selected_artist[1], layer_order)
        self._mark_dirty()
        self.populate_trace_list()
        self._render()

    def choose_figure_color(self):
        color = QColorDialog.getColor(parent=self)
        if color.isValid():
            self.schema.setdefault("figure", {})["facecolor"] = color.name()
            self._mark_dirty()
            self._render()

    def choose_plot_color(self):
        color = QColorDialog.getColor(parent=self)
        if color.isValid():
            self.plot_bg.setText(color.name())
            axes = self.schema.get("axes") or []
            if axes:
                axes[min(self.selected_axis, len(axes) - 1)]["facecolor"] = color.name()
            self._mark_dirty()
            self._render()

    def choose_trace_color(self):
        artist = self._artist()
        if not artist:
            return
        color = QColorDialog.getColor(parent=self)
        if not color.isValid():
            return
        value = color.name()
        if artist.get("type") == "scatter":
            artist["facecolors"] = [value]
        elif artist.get("type") == "bar":
            for bar in artist.get("bars") or []:
                bar["facecolor"] = value
        else:
            artist["color"] = value
        self.trace_color.setText(value)
        self._mark_dirty()
        self._render()

    def choose_marker_color(self, which):
        color = QColorDialog.getColor(parent=self)
        if not color.isValid():
            return
        if which == "face":
            self.marker_face.setText(color.name())
        else:
            self.marker_edge.setText(color.name())
        self.apply_trace()

    def choose_bar_color(self, which):
        artist = self._artist()
        if not artist:
            return
        color = QColorDialog.getColor(parent=self)
        if not color.isValid():
            return
        if which == "edge":
            self.bar_edge.setText(color.name())
            if artist.get("type") == "bar":
                for bar in artist.get("bars") or []:
                    bar["edgecolor"] = color.name()
        self.apply_trace()

    def align_axes(self, edge):
        axes = self.schema.get("axes") or []
        if not axes:
            return
        self._push_undo(f"align {edge}")
        ref = list(axes[min(self.selected_axis, len(axes) - 1)].get("position") or [0.125, 0.11, 0.775, 0.77])
        for ax in axes:
            pos = list(ax.get("position") or [0.125, 0.11, 0.775, 0.77])
            if edge == "left":
                pos[0] = ref[0]
            elif edge == "right":
                pos[0] = ref[0] + ref[2] - pos[2]
            elif edge == "bottom":
                pos[1] = ref[1]
            elif edge == "top":
                pos[1] = ref[1] + ref[3] - pos[3]
            ax["position"] = pos
        self._finish_layout_edit()

    def equal_axes_size(self, dimension):
        axes = self.schema.get("axes") or []
        if not axes:
            return
        self._push_undo(f"equal {dimension}")
        ref = list(axes[min(self.selected_axis, len(axes) - 1)].get("position") or [0.125, 0.11, 0.775, 0.77])
        index = 2 if dimension == "width" else 3
        for ax in axes:
            pos = list(ax.get("position") or [0.125, 0.11, 0.775, 0.77])
            pos[index] = ref[index]
            ax["position"] = pos
        self._finish_layout_edit()

    def distribute_axes_vertical(self):
        axes = self.schema.get("axes") or []
        if len(axes) < 3:
            return
        self._push_undo("distribute vertical")
        ordered = sorted(axes, key=lambda ax: (ax.get("position") or [0, 0, 1, 1])[1], reverse=True)
        positions = [list(ax.get("position") or [0.125, 0.11, 0.775, 0.77]) for ax in ordered]
        top = max(pos[1] + pos[3] for pos in positions)
        bottom = min(pos[1] for pos in positions)
        total_height = sum(pos[3] for pos in positions)
        gap = (top - bottom - total_height) / max(len(positions) - 1, 1)
        y = top
        for ax, pos in zip(ordered, positions):
            y -= pos[3]
            pos[1] = y
            ax["position"] = pos
            y -= gap
        self._finish_layout_edit()

    def distribute_axes_horizontal(self):
        axes = self.schema.get("axes") or []
        if len(axes) < 3:
            return
        self._push_undo("distribute horizontal")
        ordered = sorted(axes, key=lambda ax: (ax.get("position") or [0, 0, 1, 1])[0])
        positions = [list(ax.get("position") or [0.125, 0.11, 0.775, 0.77]) for ax in ordered]
        left = min(pos[0] for pos in positions)
        right = max(pos[0] + pos[2] for pos in positions)
        total_width = sum(pos[2] for pos in positions)
        gap = (right - left - total_width) / max(len(positions) - 1, 1)
        x = left
        for ax, pos in zip(ordered, positions):
            pos[0] = x
            ax["position"] = pos
            x += pos[2] + gap
        self._finish_layout_edit()

    def snap_axes_to_grid(self):
        axes = self.schema.get("axes") or []
        if not axes:
            return
        self._push_undo("snap to grid")
        for ax in axes:
            pos = list(ax.get("position") or [0.125, 0.11, 0.775, 0.77])
            ax["position"] = [round(value / 0.01) * 0.01 for value in pos]
        self._finish_layout_edit()

    def apply_axes_grid_layout(self, live=False):
        axes = self.schema.get("axes") or []
        if not axes:
            return
        self._push_undo("layout spacing" if live else "apply grid layout")
        rows = max(1, self.layout_rows.value())
        cols = max(1, self.layout_cols.value())
        if rows * cols < len(axes):
            cols = math.ceil(len(axes) / rows)
            _blocked(self.layout_cols, lambda: self.layout_cols.setValue(cols))
        left = min(self.layout_left.value(), self.layout_right.value() - 0.05)
        right = max(self.layout_right.value(), left + 0.05)
        bottom = min(self.layout_bottom.value(), self.layout_top.value() - 0.05)
        top = max(self.layout_top.value(), bottom + 0.05)
        hgap = self.layout_hgap.value()
        vgap = self.layout_vgap.value()
        available_width = right - left - hgap * (cols - 1)
        available_height = top - bottom - vgap * (rows - 1)
        width = max(available_width / cols, 0.01)
        height = max(available_height / rows, 0.01)

        for index, ax in enumerate(axes):
            row = index // cols
            col = index % cols
            x = left + col * (width + hgap)
            y = top - (row + 1) * height - row * vgap
            ax["position"] = [x, y, width, height]
        self._auto_canvas_padding_for_axes()
        self._finish_layout_edit()

    def _layout_rows_changed(self, _value=None):
        if self._updating_layout_controls:
            return
        axes_count = len(self.schema.get("axes") or [])
        if axes_count:
            rows = max(1, self.layout_rows.value())
            cols = max(1, math.ceil(axes_count / rows))
            _blocked(self.layout_cols, lambda: self.layout_cols.setValue(cols))
        self.apply_axes_grid_layout(live=True)

    def _layout_cols_changed(self, _value=None):
        if self._updating_layout_controls:
            return
        axes_count = len(self.schema.get("axes") or [])
        if axes_count:
            cols = max(1, self.layout_cols.value())
            rows = max(1, math.ceil(axes_count / cols))
            _blocked(self.layout_rows, lambda: self.layout_rows.setValue(rows))
        self.apply_axes_grid_layout(live=True)

    def restore_default_layout(self):
        axes = self.schema.get("axes") or []
        if not axes or not self._default_axes_positions:
            return
        self._push_undo("restore default layout")
        for ax, pos in zip(axes, self._default_axes_positions):
            ax["position"] = list(pos)
        self._finish_layout_edit()

    def _finish_layout_edit(self):
        self._mark_dirty()
        self.populate_figure()
        self._render(sync_interactive=False)

    def _auto_canvas_padding_for_axes(self):
        axes = self.schema.get("axes") or []
        if not axes:
            return
        fig = self.schema.setdefault("figure", {})
        width = float(fig.get("width_inches") or 8)
        height = float(fig.get("height_inches") or 6)
        positions = [list(ax.get("position") or [0.125, 0.11, 0.775, 0.77]) for ax in axes]
        min_left = min(pos[0] for pos in positions)
        max_right = max(pos[0] + pos[2] for pos in positions)
        min_bottom = min(pos[1] for pos in positions)
        max_top = max(pos[1] + pos[3] for pos in positions)
        required = max(
            0.75,
            -min_left * width if min_left < 0 else 0,
            (max_right - 1) * width if max_right > 1 else 0,
            -min_bottom * height if min_bottom < 0 else 0,
            (max_top - 1) * height if max_top > 1 else 0,
        )
        required = min(max(required + 0.1, 0.75), 5.0)
        current = float(fig.get("canvas_padding_inches") or 0.75)
        if required > current:
            fig["canvas_padding_inches"] = required
            _blocked(self.canvas_padding, lambda: self.canvas_padding.setValue(required))

    def insert_label_symbol(self):
        symbol = self.label_symbol.currentData()
        if not symbol:
            return
        target = self._active_label_edit()
        target.insert(symbol)
        target.setFocus()
        self.apply_axes()

    def insert_label_script(self, kind):
        target = self._active_label_edit()
        selected = target.selectedText()
        if selected:
            translated = _translate_script(selected, kind)
            target.insert(translated)
        else:
            text = target.text()
            cursor = target.cursorPosition()
            if cursor > 0 and text[cursor - 1].strip():
                translated = _translate_script(text[cursor - 1], kind)
                target.setText(text[: cursor - 1] + translated + text[cursor:])
                target.setCursorPosition(cursor)
            else:
                target.insert("ⁿ" if kind == "sup" else "ₙ")
        target.setFocus()
        self.apply_axes()

    def _active_label_edit(self):
        target = self.focusWidget()
        if target not in (self.ax_title, self.ax_xlabel, self.ax_ylabel):
            target = self._last_label_edit or self.ax_xlabel
        return target

    def eventFilter(self, watched, event):
        if watched in (getattr(self, "ax_title", None), getattr(self, "ax_xlabel", None), getattr(self, "ax_ylabel", None)):
            if event.type() in (QEvent.Type.FocusIn, QEvent.Type.MouseButtonPress):
                self._last_label_edit = watched
        return super().eventFilter(watched, event)

    def reset_legend_to_code(self):
        axes = self.schema.get("axes") or []
        if not axes:
            return
        legend = axes[self.selected_axis].setdefault("legend", {})
        self._ensure_one_legend_default(legend)
        legend["mode"] = "code"
        legend["loc"] = _legend_loc_name(legend.get("code_loc", legend.get("loc", "best")))
        legend["bbox_to_anchor"] = copy.deepcopy(legend.get("code_bbox_to_anchor"))
        if legend["loc"] == "best" or _is_default_legend_bbox(legend["bbox_to_anchor"]):
            legend["bbox_to_anchor"] = None
        elif not legend["bbox_to_anchor"]:
            anchor = _legend_anchor_for_loc(legend["loc"])
            legend["bbox_to_anchor"] = [anchor[0], anchor[1], 0, 0]
        self._mark_dirty()
        self.populate_axes()
        self._render(sync_interactive=False)

    def choose_grid_color(self, minor):
        button = self.minor_grid_color if minor else self.grid_color
        color = QColorDialog.getColor(parent=self)
        if color.isValid():
            button.setText(color.name())
            self.apply_axes()

    def _update_grid_control_enabled(self):
        major = self.grid.isChecked()
        minor = self.minor_grid.isChecked()
        for widget in (self.grid_color, self.grid_alpha, self.grid_width, self.grid_style):
            widget.setEnabled(major)
        for widget in (self.minor_grid_color, self.minor_grid_alpha, self.minor_grid_width, self.minor_grid_style):
            widget.setEnabled(minor)

    def add_text(self):
        axes = self.schema.get("axes") or []
        if not axes:
            return
        ax = axes[self.selected_axis]
        xlim = ax.get("xlim") or [0, 1]
        ylim = ax.get("ylim") or [0, 1]
        artist = {
            "type": "text",
            "id": f"matplotedit-text-{uuid.uuid4().hex}",
            "text": "New text",
            "x": (xlim[0] + xlim[1]) / 2,
            "y": (ylim[0] + ylim[1]) / 2,
            "color": "#000000",
            "rotation": 0,
            "ha": "center",
            "va": "center",
            "font": {"family": self.font_family.currentText() or DEFAULT_FONT_FAMILY, "size": self.label_size.value() or DEFAULT_FONT_SIZE, "weight": "normal", "style": "normal"},
            "visible": True,
        }
        ax.setdefault("artists", []).append(artist)
        self.selected_text = (self.selected_axis, len(ax["artists"]) - 1)
        self._mark_dirty()
        self.populate_text_list()
        self._select_text_item(self.selected_text)
        self._render()

    def add_annotation(self):
        axes = self.schema.get("axes") or []
        if not axes:
            return
        ax = axes[self.selected_axis]
        xlim = ax.get("xlim") or [0, 1]
        ylim = ax.get("ylim") or [0, 1]
        xspan = (xlim[1] - xlim[0]) or 1
        yspan = (ylim[1] - ylim[0]) or 1
        head = [(xlim[0] + xlim[1]) / 2, (ylim[0] + ylim[1]) / 2]
        tail = [head[0] + 0.15 * xspan, head[1] + 0.15 * yspan]
        color = "#000000"
        artist = {
            "type": "annotation",
            "id": f"matplotedit-annotation-{uuid.uuid4().hex}",
            "text": "New annotation",
            "xy": head,
            "xytext": tail,
            "color": color,
            "font": {"family": self.font_family.currentText() or DEFAULT_FONT_FAMILY, "size": self.label_size.value() or DEFAULT_FONT_SIZE, "weight": "normal", "style": "normal"},
            "arrowprops": _annotation_arrowprops("arrow", "none", "-", 1.5, 7, 7, color),
            "visible": True,
            "zorder": 3,
        }
        ax.setdefault("artists", []).append(artist)
        self.selected_text = (self.selected_axis, len(ax["artists"]) - 1)
        self._mark_dirty()
        self.populate_text_list()
        self._select_text_item(self.selected_text)
        self._render()

    def delete_text(self):
        if self.selected_text is None:
            return
        ax_i, art_i = self.selected_text
        try:
            del self.schema["axes"][ax_i]["artists"][art_i]
        except Exception:
            return
        self.selected_text = None
        self._mark_dirty()
        self.populate_text_list()
        self._render()

    def apply_text(self):
        artist = self._text_artist()
        if not artist:
            return
        artist["text"] = self.text_value.text()
        artist["x"] = self.text_x.value()
        artist["y"] = self.text_y.value()
        artist["color"] = self.text_color.text()
        artist["rotation"] = self.text_rotation.value()
        artist["visible"] = self.text_visible.isChecked()
        artist.setdefault("font", {})
        artist["font"]["family"] = self.text_font_family.currentText()
        artist["font"]["size"] = self.text_font_size.value()
        self._mark_dirty()
        self.populate_text_list()
        self._render()

    def apply_annotation(self):
        artist = self._annotation_artist()
        if not artist:
            return
        color = self.annotation_color.text() or "#000000"
        artist["text"] = self.annotation_text.text()
        artist["xy"] = [self.annotation_head_x.value(), self.annotation_head_y.value()]
        artist["xytext"] = [self.annotation_tail_x.value(), self.annotation_tail_y.value()]
        artist["color"] = color
        artist["visible"] = self.annotation_visible.isChecked()
        artist["arrowprops"] = _annotation_arrowprops(
            self.annotation_head_style.currentText(),
            self.annotation_tail_style.currentText(),
            self.annotation_line_style.currentText(),
            self.annotation_line_width.value(),
            self.annotation_head_size.value(),
            self.annotation_tail_size.value(),
            color,
        )
        artist.setdefault("font", {})
        artist["font"]["family"] = self.annotation_font_family.currentText() or DEFAULT_FONT_FAMILY
        artist["font"]["size"] = self.annotation_font_size.value() or DEFAULT_FONT_SIZE
        self._mark_dirty()
        self.populate_text_list()
        self._render()

    def choose_text_color(self):
        color = QColorDialog.getColor(parent=self)
        if color.isValid():
            self.text_color.setText(color.name())
            self.apply_text()

    def choose_annotation_color(self):
        color = QColorDialog.getColor(parent=self)
        if color.isValid():
            self.annotation_color.setText(color.name())
            self.apply_annotation()

    def _artist(self):
        if self.selected_artist is None:
            return None
        ax_i, art_i = self.selected_artist
        return self.schema["axes"][ax_i]["artists"][art_i]

    def _legend_item_count(self, ax_schema):
        count = 0
        for artist in ax_schema.get("artists") or []:
            label = artist.get("label")
            if label and not str(label).startswith("_") and artist.get("visible", True):
                count += 1
        return count or 1

    def _text_artist(self):
        if self.selected_text is None:
            return None
        ax_i, art_i = self.selected_text
        try:
            artist = self.schema["axes"][ax_i]["artists"][art_i]
        except Exception:
            return None
        return artist if artist.get("type") == "text" else None

    def _annotation_artist(self):
        artist = self._text_or_annotation_artist()
        return artist if artist and artist.get("type") == "annotation" else None

    def _text_or_annotation_artist(self):
        if self.selected_text is None:
            return None
        ax_i, art_i = self.selected_text
        try:
            artist = self.schema["axes"][ax_i]["artists"][art_i]
        except Exception:
            return None
        return artist if artist.get("type") in ("text", "annotation") else None

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open .mpe", "", "MatPlotEdit files (*.mpe *.pyfig *.json *.html);;All files (*.*)")
        if not path:
            return
        from .core import load

        self.schema = load(path)
        self.filepath = Path(path).resolve()
        self.selected_axis = 0
        self.selected_artist = None
        self.selected_text = None
        self.undo_stack = []
        self._default_axes_positions = self._current_axes_positions()
        self.dirty = False
        self.refresh_all()
        self.statusBar().showMessage(f"Opened {self.filepath}", 3000)

    def save_file(self):
        if not self.filepath:
            return self.save_file_as()
        _write_schema(self.filepath, self.schema)
        self.dirty = False
        self.setWindowTitle(self._title())
        self.statusBar().showMessage(f"Saved {self.filepath}", 3000)

    def save_file_as(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save .mpe", str(self.filepath or "figure.mpe"), "MatPlotEdit files (*.mpe);;Legacy PyFig files (*.pyfig);;JSON files (*.json)")
        if not path:
            return
        self.filepath = Path(path).with_suffix(".mpe") if Path(path).suffix == "" else Path(path)
        self.save_file()

    def export_file(self, ext):
        path, _ = QFileDialog.getSaveFileName(self, f"Export {ext.upper()}", f"figure.{ext}", f"{ext.upper()} files (*.{ext})")
        if not path:
            return
        export_figure = Figure()
        draw_schema(self.schema, export_figure)
        export_figure.savefig(path, bbox_inches="tight", dpi=float((self.schema.get("figure") or {}).get("dpi") or 100))
        self.statusBar().showMessage(f"Exported {path}", 3000)

    def on_hover(self, event):
        if self._text_drag is not None:
            self._drag_text(event)
            return
        if self._layout_pan_start is not None:
            self._pan_figure_layout(event)
            return
        self._show_nearest_point(event, pin=False)

    def on_click(self, event):
        if event.dblclick:
            self._jump_to_clicked_editor(event)
            return
        if event.inaxes is not None and event.button == 1 and self._start_text_drag(event):
            return
        if self.pan_figure_mode and event.button == 1:
            self._layout_pan_start = (
                event.x,
                event.y,
                [list(ax.get("position") or [0.125, 0.11, 0.775, 0.77]) for ax in self.schema.get("axes") or []],
            )
            self.statusBar().showMessage("Dragging entire figure layout", 2000)
            return
        if getattr(self.toolbar, "mode", ""):
            return
        legend_axis = self._legend_hit_axis(event) if event.button == 1 else None
        if legend_axis is not None:
            self._legend_drag_candidate = {"axis": legend_axis, "start": (event.x, event.y)}
            return
        self._show_nearest_point(event, pin=True)

    def on_release(self, event):
        if self._text_drag is not None:
            self._text_drag = None
            self._mark_dirty()
            self.populate_text_list()
            return
        if self._layout_pan_start is not None:
            self._layout_pan_start = None
            self._mark_dirty()
            return
        if self._legend_drag_candidate is not None:
            candidate = self._legend_drag_candidate
            self._legend_drag_candidate = None
            start_x, start_y = candidate["start"]
            end_x = event.x if event.x is not None else start_x
            end_y = event.y if event.y is not None else start_y
            if math.hypot(end_x - start_x, end_y - start_y) > 2:
                self._sync_dragged_legends(axis_index=candidate["axis"])

    def _show_nearest_point(self, event, pin=False):
        if event.inaxes is None or event.xdata is None or event.ydata is None:
            return
        point = self._nearest_point(event)
        if point is None:
            return
        label, x, y, dist = point
        msg = f"{label}\nx = {x:.6g}\ny = {y:.6g}"
        self.data_readout.setText(msg)
        self.statusBar().showMessage(msg.replace("\n", " | "), 2500 if not pin else 6000)
        if pin:
            if self._hover_annotation:
                try:
                    self._hover_annotation.remove()
                except ValueError:
                    pass
            self._hover_annotation = event.inaxes.annotate(
                f"x={x:.4g}\ny={y:.4g}",
                xy=(x, y),
                xytext=(12, 12),
                textcoords="offset points",
                bbox={"boxstyle": "round,pad=0.3", "fc": "white", "ec": "0.4", "alpha": 0.9},
                arrowprops={"arrowstyle": "->", "color": "0.3"},
            )
            self.canvas.draw_idle()

    def _nearest_point(self, event):
        best = None
        for line in event.inaxes.lines:
            xdata = line.get_xdata(orig=False)
            ydata = line.get_ydata(orig=False)
            label = line.get_label() or "line"
            if label.startswith("_"):
                label = "line"
            for x, y in zip(xdata, ydata):
                if not _finite_pair(x, y):
                    continue
                px, py = event.inaxes.transData.transform((x, y))
                dist = math.hypot(px - event.x, py - event.y)
                if best is None or dist < best[3]:
                    best = (label, float(x), float(y), dist)

        for coll in event.inaxes.collections:
            label = coll.get_label() or "scatter"
            if label.startswith("_"):
                label = "scatter"
            try:
                offsets = coll.get_offsets()
            except Exception:
                offsets = []
            for x, y in offsets:
                if not _finite_pair(x, y):
                    continue
                px, py = event.inaxes.transData.transform((x, y))
                dist = math.hypot(px - event.x, py - event.y)
                if best is None or dist < best[3]:
                    best = (label, float(x), float(y), dist)

        for patch in event.inaxes.patches:
            point = _bar_point(event, patch)
            if point and (best is None or point[3] < best[3]):
                best = point

        if best and best[3] <= 28:
            return best
        return None

    def _legend_hit_axis(self, event):
        if event.x is None or event.y is None:
            return None
        try:
            renderer = self.canvas.get_renderer()
        except Exception:
            self.canvas.draw()
            renderer = self.canvas.get_renderer()
        for idx, mpl_ax in enumerate(self.figure.axes):
            legend = mpl_ax.get_legend()
            if legend is None:
                continue
            try:
                hit, _ = legend.contains(event)
            except Exception:
                hit = False
            if not hit:
                try:
                    hit = legend.get_window_extent(renderer=renderer).contains(event.x, event.y)
                except Exception:
                    hit = False
            if hit:
                return idx
        return None

    def _sync_dragged_legends(self, populate=True, axis_index=None):
        changed = False
        try:
            renderer = self.canvas.get_renderer()
        except Exception:
            self.canvas.draw()
            renderer = self.canvas.get_renderer()
        for idx, mpl_ax in enumerate(self.figure.axes):
            if axis_index is not None and idx != axis_index:
                continue
            if idx >= len(self.schema.get("axes") or []):
                continue
            legend = mpl_ax.get_legend()
            if legend is None:
                continue
            try:
                extent = legend.get_window_extent(renderer=renderer)
                loc = _legend_loc_name(self.schema["axes"][idx].setdefault("legend", {}).get("loc", getattr(legend, "_loc", "upper left")))
                if loc == "best":
                    loc = "upper left"
                px, py = _legend_extent_anchor_point(extent, loc)
                x, y = mpl_ax.transAxes.inverted().transform((px, py))
            except Exception:
                continue
            ax_schema = self.schema["axes"][idx]
            leg_schema = ax_schema.setdefault("legend", {})
            self._ensure_one_legend_default(leg_schema)
            x, y = _clamp_anchor(float(x), float(y))
            new_xy = [x, y, 0, 0]
            if leg_schema.get("mode") != "manual":
                changed = True
            leg_schema["mode"] = "manual"
            if _legend_loc_name(leg_schema.get("loc", "best")) != loc:
                leg_schema["loc"] = loc
                changed = True
            if leg_schema.get("bbox_to_anchor") != new_xy:
                leg_schema["bbox_to_anchor"] = new_xy
                changed = True
        if changed:
            self._mark_dirty()
            if populate:
                self.populate_axes()

    def _start_text_drag(self, event):
        for text in event.inaxes.texts:
            gid = text.get_gid()
            if not gid or not (
                str(gid).startswith("matplotedit-text-")
                or str(gid).startswith("matplotedit-annotation-")
                or str(gid).startswith("pyfig-text-")
                or str(gid).startswith("pyfig-annotation-")
            ):
                continue
            try:
                hit, _ = text.contains(event)
            except Exception:
                hit = False
            if not hit:
                continue
            schema_ref = self._find_text_by_id(gid)
            if schema_ref is None:
                continue
            self._text_drag = {"gid": gid, "artist": text, "schema_ref": schema_ref}
            self.selected_text = schema_ref
            self.editor_tabs.setCurrentIndex(3)
            self._select_text_item(schema_ref)
            self.statusBar().showMessage("Dragging text", 1500)
            return True
        return False

    def _drag_text(self, event):
        if event.inaxes is None or event.xdata is None or event.ydata is None:
            return
        ax_i, art_i = self._text_drag["schema_ref"]
        artist = self.schema["axes"][ax_i]["artists"][art_i]
        if artist.get("type") == "annotation":
            artist["xytext"] = [float(event.xdata), float(event.ydata)]
        else:
            artist["x"] = float(event.xdata)
            artist["y"] = float(event.ydata)
        self._text_drag["artist"].set_position((event.xdata, event.ydata))
        self.canvas.draw_idle()

    def _find_text_by_id(self, gid):
        for ax_i, ax in enumerate(self.schema.get("axes") or []):
            for art_i, artist in enumerate(ax.get("artists") or []):
                if artist.get("type") in ("text", "annotation") and artist.get("id") == gid:
                    return (ax_i, art_i)
        return None

    def _ensure_text_ids(self):
        for ax in self.schema.get("axes") or []:
            for artist in ax.get("artists") or []:
                if artist.get("type") in ("text", "annotation") and not artist.get("id"):
                    prefix = "matplotedit-annotation" if artist.get("type") == "annotation" else "matplotedit-text"
                    artist["id"] = f"{prefix}-{uuid.uuid4().hex}"

    def _ensure_legend_defaults(self):
        for ax in self.schema.get("axes") or []:
            legend = ax.get("legend")
            if legend:
                self._ensure_one_legend_default(legend)

    def _ensure_one_legend_default(self, legend):
        if "mode" not in legend:
            legend["mode"] = "code"
        if "code_loc" not in legend:
            legend["code_loc"] = legend.get("loc", "best")
        if "code_bbox_to_anchor" not in legend:
            legend["code_bbox_to_anchor"] = copy.deepcopy(legend.get("bbox_to_anchor"))
        legend["loc"] = _legend_loc_name(legend.get("loc", "best"))
        legend["code_loc"] = _legend_loc_name(legend.get("code_loc", legend["loc"]))
        if legend["loc"] == "best" and _is_default_legend_bbox(legend.get("bbox_to_anchor")):
            legend["bbox_to_anchor"] = None
        if legend["code_loc"] == "best" and _is_default_legend_bbox(legend.get("code_bbox_to_anchor")):
            legend["code_bbox_to_anchor"] = None
        if "fontfamily" not in legend or not legend.get("fontfamily"):
            legend["fontfamily"] = DEFAULT_FONT_FAMILY
        if "fontsize" not in legend or not legend.get("fontsize"):
            legend["fontsize"] = DEFAULT_FONT_SIZE
        if "orientation" not in legend:
            legend["orientation"] = "vertical"
        if "handletextpad" not in legend:
            legend["handletextpad"] = 0.8
        if "ncol" not in legend:
            legend["ncol"] = 1

    def _ensure_font_defaults(self):
        fig = self.schema.setdefault("figure", {})
        if fig.get("canvas_padding_inches") is None:
            fig["canvas_padding_inches"] = 0.75
        if _needs_default_font(fig.get("fontfamily"), fig.get("fontsize")):
            fig["fontfamily"] = DEFAULT_FONT_FAMILY
            fig["fontsize"] = DEFAULT_FONT_SIZE
        if "title_x" not in fig:
            fig["title_x"] = 0.5
        if "title_y" not in fig:
            fig["title_y"] = 0.98
        for ax in self.schema.get("axes") or []:
            axis_font = ax.setdefault("font", {})
            if _needs_default_font(axis_font.get("family"), axis_font.get("size")):
                axis_font["family"] = DEFAULT_FONT_FAMILY
                axis_font["size"] = DEFAULT_FONT_SIZE
            for key in ("title", "xlabel", "ylabel", "zlabel"):
                text_obj = ax.get(key)
                if not isinstance(text_obj, dict):
                    continue
                font = text_obj.setdefault("font", {})
                if _needs_default_font(font.get("family"), font.get("size")):
                    font["family"] = DEFAULT_FONT_FAMILY
                    font["size"] = DEFAULT_FONT_SIZE
            xlabel = ax.get("xlabel") or {}
            ylabel = ax.get("ylabel") or {}
            if xlabel.get("text") and _needs_label_offset_default(xlabel.get("y")):
                xlabel["y"] = -0.14
            if ylabel.get("text") and _needs_label_offset_default(ylabel.get("x")):
                ylabel["x"] = -0.14
            legend = ax.get("legend")
            if legend and _needs_default_font(legend.get("fontfamily"), legend.get("fontsize")):
                legend["fontfamily"] = DEFAULT_FONT_FAMILY
                legend["fontsize"] = DEFAULT_FONT_SIZE
            for artist in ax.get("artists") or []:
                if artist.get("type") in ("text", "annotation"):
                    font = artist.setdefault("font", {})
                    if _needs_default_font(font.get("family"), font.get("size")):
                        font["family"] = DEFAULT_FONT_FAMILY
                        font["size"] = DEFAULT_FONT_SIZE

    def _ensure_trace_layer_defaults(self):
        for ax in self.schema.get("axes") or []:
            for layer, art_i in enumerate(self._trace_indices_for_axis(ax)):
                artist = ax["artists"][art_i]
                if "layer_order" not in artist:
                    artist["layer_order"] = layer
                artist["zorder"] = int(artist.get("layer_order", layer)) + 2
                if artist.get("type") == "bar":
                    for bar in artist.get("bars") or []:
                        bar["zorder"] = artist["zorder"]

    def _trace_indices_for_axis(self, ax):
        return [
            index
            for index, artist in enumerate(ax.get("artists") or [])
            if artist.get("type") not in ("text", "annotation")
        ]

    def _configure_layer_order_control(self, ax_i, art_i):
        try:
            ax = self.schema["axes"][ax_i]
            artist = ax["artists"][art_i]
        except Exception:
            return
        trace_indices = self._trace_indices_for_axis(ax)
        max_layer = max(0, len(trace_indices) - 1)
        value = int(artist.get("layer_order", artist.get("zorder", 0)))
        if art_i in trace_indices and "layer_order" not in artist:
            value = trace_indices.index(art_i)
        value = min(max(value, 0), max_layer)

        def update():
            self.trace_zorder.setRange(0, max_layer)
            self.trace_zorder.setValue(value)

        _blocked(self.trace_zorder, update)

    def _set_trace_layer_order(self, ax_i, art_i, requested_layer):
        try:
            ax = self.schema["axes"][ax_i]
        except Exception:
            return
        trace_indices = self._trace_indices_for_axis(ax)
        if art_i not in trace_indices:
            return
        requested_layer = min(max(int(requested_layer), 0), len(trace_indices) - 1)
        original_order = {idx: position for position, idx in enumerate(trace_indices)}
        trace_indices.sort(key=lambda idx: int(ax["artists"][idx].get("layer_order", original_order[idx])))
        trace_indices.remove(art_i)
        trace_indices.insert(requested_layer, art_i)
        for layer, idx in enumerate(trace_indices):
            artist = ax["artists"][idx]
            artist["layer_order"] = layer
            artist["zorder"] = layer + 2
            if artist.get("type") == "bar":
                for bar in artist.get("bars") or []:
                    bar["zorder"] = layer + 2

    def set_pan_figure_mode(self, enabled):
        self.pan_figure_mode = enabled
        self._layout_pan_start = None
        self.statusBar().showMessage(
            "Pan Figure Layout: drag anywhere on the figure to move all axes" if enabled else "Pan Figure Layout off",
            3000,
        )

    def _pan_figure_layout(self, event):
        if self._layout_pan_start is None:
            return
        start_x, start_y, start_positions = self._layout_pan_start
        bbox = self.canvas.figure.bbox
        dx = (event.x - start_x) / max(float(bbox.width), 1.0)
        dy = (event.y - start_y) / max(float(bbox.height), 1.0)
        for ax_data, pos in zip(self.schema.get("axes") or [], start_positions):
            ax_data["position"] = [
                min(max(pos[0] + dx, -0.5), 1.5),
                min(max(pos[1] + dy, -0.5), 1.5),
                pos[2],
                pos[3],
            ]
        self._render()

    def _jump_to_clicked_editor(self, event):
        if event.inaxes is None:
            return
        ax_index = self._axes_index(event.inaxes)
        if ax_index is not None:
            self.selected_axis = ax_index
            self.axis_select.setCurrentIndex(ax_index)

        target = self._clicked_text_target(event)
        if target:
            tab, widget, message = target
            self.editor_tabs.setCurrentWidget(tab)
            widget.setFocus()
            widget.selectAll() if hasattr(widget, "selectAll") else None
            self.statusBar().showMessage(message, 3000)
            return

        self.editor_tabs.setCurrentIndex(1)
        self.statusBar().showMessage("Axes selected", 2000)

    def _clicked_text_target(self, event):
        ax = event.inaxes
        checks = [
            (ax.xaxis.label, self._axes_tab_widget(), self.ax_xlabel, "Editing X label"),
            (ax.yaxis.label, self._axes_tab_widget(), self.ax_ylabel, "Editing Y label"),
            (ax.title, self._axes_tab_widget(), self.ax_title, "Editing axes title"),
        ]
        legend = ax.get_legend()
        if legend is not None:
            checks.append((legend, self._axes_tab_widget(), self.legend_title, "Editing legend"))
        for tick in ax.get_xticklabels():
            checks.append((tick, self._axes_tab_widget(), self.xticks_edit, "Editing X ticks"))
        for tick in ax.get_yticklabels():
            checks.append((tick, self._axes_tab_widget(), self.yticks_edit, "Editing Y ticks"))

        for artist, tab, widget, message in checks:
            try:
                hit, _ = artist.contains(event)
            except Exception:
                hit = False
            if hit:
                return tab, widget, message
        return None

    def _axes_tab_widget(self):
        return self.editor_tabs.widget(1)

    def _axes_index(self, mpl_ax):
        for idx, candidate in enumerate(self.figure.axes):
            if candidate is mpl_ax:
                return idx
        return None

    def _select_text_item(self, target):
        for row in range(self.text_list.count()):
            item = self.text_list.item(row)
            if item.data(Qt.ItemDataRole.UserRole) == target:
                self.text_list.setCurrentItem(item)
                break

    def _axis_label(self, index):
        axes = self.schema.get("axes") or []
        if index < 0 or index >= len(axes):
            return "No plot selected"
        title = _axis_title_text(axes[index])
        suffix = f" - {title}" if title else ""
        return f"Plot {index + 1}{suffix}"

    def closeEvent(self, event):
        if not self.dirty:
            event.accept()
            return
        answer = QMessageBox.question(
            self,
            "Unsaved changes",
            "Save changes before closing?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Save:
            self.save_file()
            event.accept()
        elif answer == QMessageBox.StandardButton.Discard:
            event.accept()
        else:
            event.ignore()


def run_app(schema=None, filepath=None):
    app = QApplication.instance() or QApplication(sys.argv)
    window = MatPlotEditWindow(schema=schema, filepath=filepath)
    window.show()
    return app.exec()


def _write_schema(path, schema):
    Path(path).write_text(json.dumps(schema, indent=2), encoding="utf-8")


def _empty_schema():
    return {
        "version": "1.0.0",
        "generator": "MatPlotEdit",
        "figure": {
            "width_inches": 8,
            "height_inches": 6,
            "dpi": 100,
            "title": "",
            "fontfamily": DEFAULT_FONT_FAMILY,
            "fontsize": DEFAULT_FONT_SIZE,
            "canvas_padding_inches": 0.75,
        },
        "axes": [],
    }


def _spin(minimum, maximum, step):
    spin = QDoubleSpinBox()
    spin.setRange(minimum, maximum)
    spin.setDecimals(6)
    spin.setSingleStep(step)
    return spin


def _int_spin(minimum, maximum):
    spin = QSpinBox()
    spin.setRange(minimum, maximum)
    return spin


def _slider(minimum, maximum):
    slider = QSlider(Qt.Orientation.Horizontal)
    slider.setRange(minimum, maximum)
    slider.setTickPosition(QSlider.TickPosition.TicksBelow)
    slider.setTickInterval(max((maximum - minimum) // 10, 1))
    return slider


def _section_label(text):
    label = QLabel(text)
    label.setStyleSheet(
        "font-weight: 700;"
        "color: #1f2937;"
        "background: #eef2f7;"
        "border: 1px solid #cfd7e3;"
        "border-left: 4px solid #4f6f9f;"
        "padding: 6px 8px;"
        "margin-top: 10px;"
    )
    return label


def _control_grid(items, columns=2):
    widget = QWidget()
    grid = QGridLayout(widget)
    grid.setContentsMargins(0, 2, 0, 2)
    grid.setHorizontalSpacing(10)
    grid.setVerticalSpacing(6)
    for index, (label_text, control) in enumerate(items):
        row = index // columns
        col = index % columns
        cell = QWidget()
        cell_layout = QVBoxLayout(cell)
        cell_layout.setContentsMargins(0, 0, 0, 0)
        cell_layout.setSpacing(2)
        label = QLabel(label_text)
        label.setStyleSheet("color: #555; font-size: 11px;")
        cell_layout.addWidget(label)
        cell_layout.addWidget(control)
        grid.addWidget(cell, row, col)
    return widget


def _button_grid(items, columns=2):
    widget = QWidget()
    grid = QGridLayout(widget)
    grid.setContentsMargins(0, 2, 0, 2)
    grid.setHorizontalSpacing(8)
    grid.setVerticalSpacing(6)
    for index, (label, callback) in enumerate(items):
        button = QPushButton(label)
        button.clicked.connect(lambda checked=False, cb=callback: cb())
        grid.addWidget(button, index // columns, index % columns)
    return widget


def _thick_scrollbar_style():
    return """
    QScrollBar:horizontal {
        height: 24px;
        margin: 0 24px 0 24px;
        background: #eef2f7;
        border: 1px solid #cfd7e3;
    }
    QScrollBar:vertical {
        width: 24px;
        margin: 24px 0 24px 0;
        background: #eef2f7;
        border: 1px solid #cfd7e3;
    }
    QScrollBar::handle:horizontal,
    QScrollBar::handle:vertical {
        background: #8a98ad;
        border-radius: 6px;
        min-width: 48px;
        min-height: 48px;
    }
    QScrollBar::handle:horizontal:hover,
    QScrollBar::handle:vertical:hover {
        background: #5f6f86;
    }
    QScrollBar::add-line:horizontal,
    QScrollBar::sub-line:horizontal {
        width: 24px;
        background: #d7dee9;
        border: 1px solid #c5cedb;
    }
    QScrollBar::add-line:vertical,
    QScrollBar::sub-line:vertical {
        height: 24px;
        background: #d7dee9;
        border: 1px solid #c5cedb;
    }
    QScrollBar::add-page:horizontal,
    QScrollBar::sub-page:horizontal,
    QScrollBar::add-page:vertical,
    QScrollBar::sub-page:vertical {
        background: none;
    }
    """


def _font_names():
    return [
        DEFAULT_FONT_FAMILY,
        "Arial",
        "Calibri",
        "Cambria",
        "Georgia",
        "Courier New",
        "serif",
        "sans-serif",
        "monospace",
    ]


def _needs_default_font(family, size):
    family = (family or "").lower()
    try:
        size_value = float(size) if size is not None else 0
    except Exception:
        size_value = 0
    generic = not family or family in {"sans-serif", "dejavu sans", "arial"}
    small_or_missing = not size_value or size_value <= 12
    return generic and small_or_missing


def _needs_label_offset_default(value):
    try:
        numeric = float(value)
    except Exception:
        return False
    return (
        abs(numeric) < 1e-9
        or abs(numeric + 0.08) < 1e-9
        or abs(numeric + 0.10) < 1e-9
        or abs(numeric + 0.12) < 1e-9
    )


def _translate_script(text, kind):
    table = SUPERSCRIPT_CHARS if kind == "sup" else SUBSCRIPT_CHARS
    translated = text.translate(table)
    if translated == text and text:
        marker = "^" if kind == "sup" else "_"
        return f"${marker}{{\\mathrm{{{text}}}}}$"
    return translated


def _blocked(widget, callback):
    old = widget.blockSignals(True)
    try:
        callback()
    finally:
        widget.blockSignals(old)


def _artist_color(artist):
    if artist.get("type") == "scatter":
        colors = artist.get("facecolors") or []
        return colors[0] if colors else None
    if artist.get("type") == "bar":
        bars = artist.get("bars") or []
        return bars[0].get("facecolor") if bars else None
    return artist.get("color")


def _finite_pair(x, y):
    try:
        return math.isfinite(float(x)) and math.isfinite(float(y))
    except Exception:
        return False


def _bar_point(event, patch):
    required = ("get_x", "get_y", "get_width", "get_height")
    if not all(hasattr(patch, name) for name in required):
        return None
    try:
        x0 = float(patch.get_x())
        y0 = float(patch.get_y())
        width = float(patch.get_width())
        height = float(patch.get_height())
    except Exception:
        return None
    if width == 0 or height == 0:
        return None

    xmin, xmax = sorted((x0, x0 + width))
    ymin, ymax = sorted((y0, y0 + height))
    x = x0 + width / 2
    y = y0 + height
    px, py = event.inaxes.transData.transform((x, y))
    dist = math.hypot(px - event.x, py - event.y)
    inside = xmin <= event.xdata <= xmax and ymin <= event.ydata <= ymax
    if not inside and dist > 28:
        return None

    label = patch.get_label() or "bar"
    if label.startswith("_"):
        label = "bar"
    return (label, x, y, 0 if inside else dist)


def _legend_loc_name(loc):
    if isinstance(loc, str):
        return loc
    loc_map = {
        0: "best",
        1: "upper right",
        2: "upper left",
        3: "lower left",
        4: "lower right",
        5: "right",
        6: "center left",
        7: "center right",
        8: "lower center",
        9: "upper center",
        10: "center",
    }
    return loc_map.get(loc, "best")


def _legend_anchor_for_loc(loc):
    anchors = {
        "best": (0.98, 0.98),
        "upper right": (1.0, 1.0),
        "upper left": (0.0, 1.0),
        "lower left": (0.0, 0.0),
        "lower right": (1.0, 0.0),
        "right": (1.0, 0.5),
        "center left": (0.0, 0.5),
        "center right": (1.0, 0.5),
        "lower center": (0.5, 0.0),
        "upper center": (0.5, 1.0),
        "center": (0.5, 0.5),
    }
    return anchors.get(_legend_loc_name(loc), (1.0, 1.0))


def _legend_extent_anchor_point(extent, loc):
    name = _legend_loc_name(loc)
    mid_x = (extent.x0 + extent.x1) / 2
    mid_y = (extent.y0 + extent.y1) / 2
    points = {
        "upper right": (extent.x1, extent.y1),
        "upper left": (extent.x0, extent.y1),
        "lower left": (extent.x0, extent.y0),
        "lower right": (extent.x1, extent.y0),
        "right": (extent.x1, mid_y),
        "center right": (extent.x1, mid_y),
        "center left": (extent.x0, mid_y),
        "lower center": (mid_x, extent.y0),
        "upper center": (mid_x, extent.y1),
        "center": (mid_x, mid_y),
    }
    return points.get(name, (extent.x0, extent.y1))


def _clamp_anchor(x, y):
    return (min(max(float(x), -0.25), 1.25), min(max(float(y), -0.25), 1.25))


def _is_default_legend_bbox(bbox):
    if not bbox or len(bbox) < 2:
        return True
    try:
        x = float(bbox[0])
        y = float(bbox[1])
        width = float(bbox[2]) if len(bbox) > 2 else 0
        height = float(bbox[3]) if len(bbox) > 3 else 0
    except Exception:
        return False
    full_axes = abs(x) < 1e-9 and abs(y) < 1e-9 and abs(width - 1) < 1e-9 and abs(height - 1) < 1e-9
    origin_point = abs(x) < 1e-9 and abs(y) < 1e-9 and abs(width) < 1e-9 and abs(height) < 1e-9
    return full_axes or origin_point


def _clamp_legend_bbox(bbox):
    if not bbox or len(bbox) < 2:
        return [0.98, 0.98, 0, 0]
    x, y = _clamp_anchor(bbox[0], bbox[1])
    return [x, y, bbox[2] if len(bbox) > 2 else 0, bbox[3] if len(bbox) > 3 else 0]


def _line_style_from_ui(style):
    mapping = {
        "solid": "-",
        "dashed": "--",
        "dashdot": "-.",
        "dotted": ":",
        "None": "None",
    }
    return mapping.get(style, style)


def _bar_edge_color(artist):
    if artist.get("type") != "bar":
        return None
    bars = artist.get("bars") or []
    if not bars:
        return None
    return bars[0].get("edgecolor")


def _annotation_arrowprops(head, tail, linestyle, linewidth, head_size, tail_size, color):
    head = head or "none"
    tail = tail or "none"
    linestyle = linestyle or "-"
    arrowstyle = _arrowstyle_for_endpoints(head, tail)
    return {
        "arrowstyle": arrowstyle,
        "color": color or "#000000",
        "head": head,
        "tail": tail,
        "linestyle": linestyle,
        "linewidth": linewidth,
        "head_size": head_size,
        "tail_size": tail_size,
        "mutation_scale": max(float(head_size or 7), float(tail_size or 7)) * 2,
    }


def _arrowstyle_for_endpoints(head, tail):
    head_arrow = head in {"arrow", "triangle arrow", "filled triangle", "simple arrow", "fancy arrow", "wedge"}
    tail_arrow = tail in {"arrow", "triangle arrow", "filled triangle", "simple arrow", "fancy arrow", "wedge"}
    if head_arrow and tail_arrow:
        if head in {"triangle arrow", "filled triangle"} or tail in {"triangle arrow", "filled triangle"}:
            return "<|-|>"
        return "<->"
    if head in {"simple arrow", "fancy arrow", "wedge"}:
        return {"simple arrow": "simple", "fancy arrow": "fancy", "wedge": "wedge"}[head]
    if head in {"triangle arrow", "filled triangle"}:
        return "-|>"
    if tail in {"triangle arrow", "filled triangle"}:
        return "<|-"
    if head_arrow:
        return "->"
    if tail_arrow:
        return "<-"
    return "-"


def _annotation_endpoint_from_props(props, end):
    props = props or {}
    value = props.get(end)
    if value:
        return value
    endpoint = props.get("endpoint")
    if endpoint == f"dot {end}":
        return "dot"
    if endpoint == "arrow head" and end == "head":
        return "arrow"
    if endpoint == "arrow tail" and end == "tail":
        return "arrow"
    if endpoint == "double arrow":
        return "arrow"
    arrowstyle = str((props or {}).get("arrowstyle") or "->")
    if end == "head" and arrowstyle in ("-|>", "<|-|>"):
        return "triangle arrow"
    if end == "tail" and arrowstyle in ("<|-", "<|-|>"):
        return "triangle arrow"
    if end == "head" and arrowstyle in ("simple", "fancy", "wedge"):
        return {"simple": "simple arrow", "fancy": "fancy arrow", "wedge": "wedge"}[arrowstyle]
    if end == "head" and arrowstyle in ("->", "<->"):
        return "arrow"
    if end == "tail" and arrowstyle in ("<-", "<->"):
        return "arrow"
    return "none"


def _axis_title_text(ax):
    return ((ax.get("title") or {}).get("text") or "").strip()


def _parse_numbers(text):
    values = []
    for part in text.replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            values.append(float(part))
        except ValueError:
            continue
    return values


def _format_numbers(values):
    if not values:
        return ""
    out = []
    for value in values:
        if value is None:
            continue
        try:
            out.append(f"{float(value):g}")
        except Exception:
            pass
    return ", ".join(out)


def _layout_metrics(axes):
    positions = [list(ax.get("position") or [0.125, 0.11, 0.775, 0.77]) for ax in axes]
    if not positions:
        return {"rows": 1, "cols": 1, "hgap": 0.08, "vgap": 0.08, "left": 0.12, "right": 0.95, "bottom": 0.12, "top": 0.90}

    left = min(pos[0] for pos in positions)
    right = max(pos[0] + pos[2] for pos in positions)
    bottom = min(pos[1] for pos in positions)
    top = max(pos[1] + pos[3] for pos in positions)

    cols = len(_unique_rounded([pos[0] for pos in positions]))
    rows = len(_unique_rounded([pos[1] for pos in positions]))
    cols = max(1, min(cols, len(positions)))
    rows = max(1, min(rows, len(positions)))

    x_positions = sorted(_unique_rounded([pos[0] for pos in positions]))
    y_positions = sorted(_unique_rounded([pos[1] for pos in positions]))
    widths = [pos[2] for pos in positions]
    heights = [pos[3] for pos in positions]
    avg_width = sum(widths) / len(widths)
    avg_height = sum(heights) / len(heights)
    hgap = 0.08
    vgap = 0.08
    if len(x_positions) > 1:
        hgap = max(0, min(x_positions[i + 1] - x_positions[i] for i in range(len(x_positions) - 1)) - avg_width)
    if len(y_positions) > 1:
        vgap = max(0, min(y_positions[i + 1] - y_positions[i] for i in range(len(y_positions) - 1)) - avg_height)

    return {
        "rows": rows,
        "cols": cols,
        "hgap": round(hgap, 3),
        "vgap": round(vgap, 3),
        "left": round(left, 3),
        "right": round(right, 3),
        "bottom": round(bottom, 3),
        "top": round(top, 3),
    }


def _unique_rounded(values, tolerance=0.03):
    unique = []
    for value in sorted(float(v) for v in values):
        if not unique or abs(value - unique[-1]) > tolerance:
            unique.append(value)
    return unique


