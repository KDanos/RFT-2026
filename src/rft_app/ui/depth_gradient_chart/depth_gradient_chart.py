from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6.QtCore import QPoint, QSignalBlocker, Qt
from PyQt6.QtWidgets import QMenu, QWidget
import numpy as np
import pandas as pd
import pyqtgraph as pg

from model_classes import ColumnSpec
from project import AnalysisView, ProjectDataManager
from model.canonical_names import CANONICAL_VERTICAL_DEPTH
from model.view_state import RectAnnotation, StraightLineAnnotation
from ui.depth_gradient_chart.depth_chart_menu import DepthChartMenu
from ui.depth_gradient_chart.fluid_line_pressure import FluidLinePressure
from ui.depth_gradient_chart.line_annot import LineAnnot
from ui.depth_gradient_chart.rectangle_annotation import RectangleAnnotation
from ui.main_window.project_signals import ProjectSignals
from units.units_normalisation import (
    UREG,
    app_unit_to_pint,
    convert_array_to_user_units,
    identify_si_storage_unit,
    )

if TYPE_CHECKING:
    from ui.annotations.annotations_bar import AnnotationsBar
    from ui.analysis_view.analysis_view_data_manager import ScatterSeriesDefinition

class ScatterItemKD(pg.ScatterPlotItem):
    """Scatter series with a single-spot ViewBox tooltip.
    Same as pyqtgraph ScatterPlotItem, except hoverEvent shows tip text for
    only the topmost hovered spot (not up to three joined tips).
    Still used today
    - tip= callable (e.g. chart._point_tip) via opts["tip"]
    - hoverable gate, _maskAt / exit mask, ViewBox setToolTip, _toolTipCleared
    - points()[new][::-1] so points[0] is the top spot
    Present for future use (inactive with current chart options)
    - old / old^new / sourceRect / updateSpots inside _hasHoverStyle():
      only runs if hoverPen / hoverBrush / hoverSize / hoverSymbol are set
    - sigHovered.emit(...): available for listeners; chart does not connect it
    """

    # Inherited variables
    # None

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)

    #--------Public API--------

    def hoverEvent(self, ev) -> None:
        if not self.opts["hoverable"]: 
            return

        old = self.data["hovered"] 

        if ev.exit: 
            new= np.zeros_like(self.data["hovered"])  # new is a boolean mask.
        else: 
            new = self._maskAt(ev.pos())

        if self._hasHoverStyle(): 
            self.data["sourceRect"][old^new] = 0
            self.data["hovered"] =new
            self.updateSpots()

        points = self.points()[new][::-1] 
        vb = self.getViewBox()
        
        if vb is not None and self.opts["tip"] is not None: # self.opts["tips"] is either the callable (when ScatterPlotItem.tip = method) or None when the user does not want to see a tip text
            if len(points)>0:
                pt = points[0]
                text = self.opts["tip"](
                    x = pt.pos().x(), 
                    y = pt.pos().y(), 
                    data = pt.data(),
                )
                vb.setToolTip (text)
                self._toolTipCleared = False
            
            elif not self._toolTipCleared:
                vb.setToolTip("")    
                self._toolTipCleared = True 

        self.sigHovered.emit(self, points, ev)


class DepthGradientChart(pg.PlotWidget):
    TOOL_ARROW = "arrow"
    TOOL_CIRCLE = "circle"
    TOOL_LINE = "straight_line"
    TOOL_SQUARE = "square"
    TOOL_TEXT = "text_box"

    # Inherited variables
    # None

    def __init__(
        self,
        parent: QWidget,
        view: AnalysisView,
        project: ProjectDataManager,
        signals: ProjectSignals,
        x_axis: str = "",
        col_specs: list[ColumnSpec] | None = None,
        chart_id: str = "",
        ) -> None:
        super().__init__(parent)

        # Set project variables
        self.view: AnalysisView = view
        self.project: ProjectDataManager = project
        self.signals: ProjectSignals = signals

        # Set module variables
        self.x_axis: str = x_axis
        self.col_specs: list[ColumnSpec] | None = col_specs
        self.chart_id: str = chart_id
        self.vb_menu: QMenu | None = None
        self.df: pd.DataFrame | None = None
        self.all_scatter_plot_items: list[pg.ScatterPlotItem] = []
        self.all_lines: list[LineAnnot] = []
        self.all_visible_fluids: list[FluidLinePressure] = []
        self.all_rectangles: list[RectangleAnnotation] = []
        self.annotations_bar: AnnotationsBar | None = None
        self.fluid_tip_active: bool = False
        self.can_emit_y_range: bool = False

        # Initialisation methods
        self._extract_quantity_and_units()
        self._create_line_drawing_variables()
        self._build_ui()
        self.refresh_self()
        self._connect_signals()

    #--------Private UI--------

    def _begin_draw_preview(self) -> None:
        pen = pg.mkPen("black", width=1, style=Qt.PenStyle.DashLine)
        if self.draw_tool == self.TOOL_LINE:
            self.preview_drawing_item = pg.PlotDataItem(pen=pen)
        elif self.draw_tool == self.TOOL_SQUARE:
            self.preview_drawing_item = pg.RectROI(
                pos=self.first_click,
                size=(1e-9, 1e-9),
                pen=pen,
                invertible=True,
                )

        self.addItem(self.preview_drawing_item)
        self.preview_drawing_item.hide()

    def _build_plot_menu(self) -> QMenu:
        menu = DepthChartMenu(self)
        if self.vb_menu is not None:
            self.vb_menu.setTitle("Plot view")
            menu.addMenu(self.vb_menu)

        ctrl = self.getPlotItem().ctrlMenu
        if ctrl is not None:
            ctrl.setTitle("Plot Options")
            menu.addMenu(ctrl)
        return menu

    def _build_ui(self) -> None:
        self._format_chart()
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

        # Keep pyqtgraph default menu for nesting; disable auto-popup on right-click
        self.vb_menu = self.getViewBox().menu
        self.getPlotItem().setMenuEnabled(False)
       
        # Error if no AnalysisView is allocated to the graph
        assert self.view is not None, "DepthGradientChart requires a view"

        # Build chart widgets from SSOT annotations on the AnalysisView
        self._rebuild_all_lines_from_annotations()
        self._rebuild_all_rectangles_from_annotations()
        
    def _clear_draw_preview_item(self) -> None:
        if self.preview_drawing_item is not None:
            self.removeItem(self.preview_drawing_item)
            self.preview_drawing_item = None
        self.first_click = None

    def _connect_signals(self) -> None:
        self.customContextMenuRequested.connect(self._show_menu)
        self.scene().sigMouseClicked.connect(self._on_plot_left_click_rebuild)
        self.scene().sigMouseMoved.connect(self._on_plot_mouse_move)
        
    def _convert_array_to_user_units(
        self,
        data: np.ndarray,
        quantity_key: str,
        user_unit: str,
        ) -> np.ndarray:
        si_unit = app_unit_to_pint(identify_si_storage_unit(quantity_key))
        pint_user_unit = app_unit_to_pint(user_unit)
        return UREG.Quantity(data, si_unit).to(pint_user_unit).magnitude

    def _create_line_drawing_variables(self) -> None:
        self.draw_tool: str | None = None
        self.first_click: tuple[float, float] | None = None
        self.preview_drawing_item: pg.GraphicsObject | None = None

    def _end_draw_square(self) -> None:
        pos = self.preview_drawing_item.pos()
        size = self.preview_drawing_item.size()
        position = (float(pos.x()), float(pos.y()))
        rect_size = (float(size.x()), float(size.y()))

        new_rect = RectangleAnnotation(
            self,
            position=position,
            size=rect_size,
            )
        self.addItem(new_rect)
        self.all_rectangles.append(new_rect)
        new_rect.refresh_geometry()

        self.draw_tool = None
        self._clear_draw_preview_item()

        to_save = RectAnnotation(
            pos_si=new_rect.position,
            size_si=new_rect.size_si,
            color=str(new_rect.color),
            chart_id=self.chart_id,
            rect_id=new_rect.id,
            )
        self.view.annotations.append(to_save)
        self.project.mark_modified()

        if self.annotations_bar is not None:
            self.annotations_bar.clear_tool_selection()

    def _end_draw_straight_line(self) -> None:
        self.add_straight_line_annotation(
            starting_point=self.first_click,
            end_point=self.line_end,
            )

        self.draw_tool = None
        self._clear_draw_preview_item()

        if self.annotations_bar is not None:
            self.annotations_bar.clear_tool_selection()

    def _extract_quantity_and_units(self) -> None:
        specs_by_name = {s.name: s for s in self.col_specs}
        self.x_spec = specs_by_name.get(self.x_axis)
        if not self.x_spec:
            return

        self.x_quantity_key = self.x_spec.quantity_key
        self.x_unit = self.x_spec.unit

        self.y_spec = specs_by_name.get(CANONICAL_VERTICAL_DEPTH)
        self.y_quantity_key = self.y_spec.quantity_key
        self.y_unit = self.y_spec.unit

    def _finish_draw(self) -> None:
        if self.draw_tool == self.TOOL_LINE:
            self._end_draw_straight_line()
        elif self.draw_tool == self.TOOL_SQUARE:
            self._end_draw_square()

    def _format_chart(self) -> None:
        self.setBackground("white")
        self.invertY(True)

        y_label = f"{CANONICAL_VERTICAL_DEPTH} ({self.y_unit})"
        self.setLabel("left", y_label)
        x_label = f"{self.x_axis} ({self.x_unit})"
        self.setLabel("bottom", x_label)

        self.getAxis("left").enableAutoSIPrefix(False)
        self.getAxis("bottom").enableAutoSIPrefix(False)

    def _is_in_rectangle(
        self,
        rect: RectangleAnnotation,
        mouse_view: object,
        ) -> bool:
        pos = rect.pos()
        size = rect.size()
        x0, x1 = sorted((float(pos.x()), float(pos.x()) + float(size.x())))
        y0, y1 = sorted((float(pos.y()), float(pos.y()) + float(size.y())))
        mx, my = float(mouse_view.x()), float(mouse_view.y())
        return x0 <= mx <= x1 and y0 <= my <= y1

    def _is_near_line(
        self,
        line: LineAnnot,
        mouse_view: object,
        px_tol: float = 10,
        ) -> bool:
        p0, p1 = line.listPoints()
        p0 = line.mapToView(p0)
        p1 = line.mapToView(p1)

        x0, y0 = p0.x(), p0.y()
        x1, y1 = p1.x(), p1.y()

        mx, my = float(mouse_view.x()), float(mouse_view.y())

        dx, dy = x1 - x0, y1 - y0
        length_sq = dx * dx + dy * dy
        if length_sq == 0:
            t = 0.0
        else:
            t = ((mx - x0) * dx + (my - y0) * dy) / length_sq
            t = max(0.0, min(1.0, t))

        nearest_x = x0 + t * dx
        nearest_y = y0 + t * dy

        vb = self.getViewBox()
        p_mouse = vb.mapViewToScene(pg.Point(mx, my))
        p_near = vb.mapViewToScene(pg.Point(nearest_x, nearest_y))
        dist_px = ((p_mouse.x() - p_near.x()) ** 2 + (p_mouse.y() - p_near.y()) ** 2) ** 0.5
        return dist_px <= px_tol
                
    def _on_plot_left_click_rebuild(self, event) -> None:
        if not self.draw_tool or event.button() != Qt.MouseButton.LeftButton:
            return

        mouse_point = self.getViewBox().mapSceneToView(event.scenePos())
        x, y = mouse_point.x(), mouse_point.y()
        if self.first_click is None:
            self.first_click = (x, y)
            self._begin_draw_preview()
        else:
            self._finish_draw()

    def _on_plot_mouse_move(self, pos: QPoint) -> None:
        # If over a fluid line, activate its tip
        self._update_fluid_line_pressure_tip(pos)

        # Exit if annotation drawing has not been initiated
        if self.first_click is None or self.preview_drawing_item is None:
            return

        # Identify what annotation is to be drawn and execute
        if self.draw_tool == self.TOOL_LINE:
            self._track_preview_line(pos)
        elif self.draw_tool == self.TOOL_SQUARE:
            self._track_rectangle_size(pos)
   
    def _paint_all_fluids(self) -> None:
        self.all_visible_fluids.clear()
        for fluid in self.view.sidebar.visible_fluids:
            self.all_visible_fluids.append(
                FluidLinePressure(parent=self, fluid=fluid, signals=self.signals)
                )

        for line in self.all_visible_fluids:
            self.removeItem(line)
            line.extract_units_and_quantities()
            line.refresh_geometry()
            self.addItem(line)

    def _paint_all_lines(self) -> None:
        self._rebuild_all_lines_from_annotations()
        for line in self.all_lines:
            line.extract_units_and_quantities()
            line.refresh_geometry()
            self.addItem(line)

    def _paint_all_rectangles(self) -> None:
        
        self._rebuild_all_rectangles_from_annotations()        
        for rect in self.all_rectangles:
            rect.extract_units_and_quantities()
            rect.refresh_geometry()
            self.addItem(rect)

    def _paint_all_scatter_items(self) -> None:
        for scatter in self.all_scatter_plot_items:
            self.removeItem(scatter)
            self.addItem(scatter)

    def _point_tip(self, x: float, y: float, data) -> str:
        lines: list[str] = []
        if data.primary_key is not None:
            lines.append(f"{data.primary_key}: {data.primary_value}")
        if data.secondary_key is not None:
            lines.append(f"{data.secondary_key}: {data.secondary_value}")
        if len(lines) > 0:
            lines.append("")
        lines.append(f"{CANONICAL_VERTICAL_DEPTH}: {y:.3g} ({self.y_unit})")
        lines.append(f"{self.x_axis}: {x:.3g} ({self.x_unit})")
        return "\n".join(lines)
    
    def _rebuild_all_lines_from_annotations(self) -> None:
        """Rebuild this chart's all_lines from view.annotations
        (StraightLineAnnotation rows for this chart_id)."""
        # Clear the existing lines list
        self.all_lines.clear()

        # line_ids across the view; same id on more than one row means mirrored
        line_ids = [
            ann.line_id for ann in self.view.annotations
            if isinstance(ann, StraightLineAnnotation)
            ]

        # Create a LineAnnot for each StraightLineAnnotation belonging to this chart
        for a in self.view.annotations:
            if isinstance(a, StraightLineAnnotation) and a.chart_id == self.chart_id:
                new_line = LineAnnot(
                    parent=self,
                    signals=self.signals,
                    starting_point=a.start_si,
                    end_point=a.end_si,
                    points_are_si=True,
                    color=a.color,
                    )
                # Assign the SSOT persisted line_id (not part of the constructor)
                new_line.id = a.line_id
                # Set is_mirrored if the same line_id appears more than once in view annotations
                new_line.is_mirrored = line_ids.count(a.line_id) > 1
                # Update the all_lines list
                self.all_lines.append(new_line)

    def _rebuild_all_rectangles_from_annotations(self) -> None:
        """Rebuild this chart's all_rectangles from view.annotations
        (RectAnnotation rows for this chart_id)."""
        # Clear the existing rectangle list
        self.all_rectangles.clear()

        # Create a RectangleAnnotation for each RectAnnotation belonging to this chart
        for a in self.view.annotations:
            if isinstance(a, RectAnnotation) and a.chart_id == self.chart_id:
                new_rect = RectangleAnnotation(
                    parent=self,
                    position=a.pos_si,
                    size=a.size_si,
                    color=a.color,
                    points_are_si=True,
                    )
                # Assign the SSOT persisted rect_id (not part of the constructor)
                new_rect.id = a.rect_id
                # Update the all_rectangles list
                self.all_rectangles.append(new_rect)

    def _show_menu(self, pos: QPoint) -> None:
        scene_pos = self.mapToScene(pos)
        mouse = self.getViewBox().mapSceneToView(scene_pos)
        menu = None

        for line in self.all_lines + self.all_visible_fluids:
            if self._is_near_line(line, mouse):
                menu = line.build_menu()
                break

        if menu is None:
            for rect in self.all_rectangles:
                if self._is_in_rectangle(rect, mouse):
                    menu = rect.build_menu()
                    break

        if menu is None:
            menu = self._build_plot_menu()
        menu.exec(self.mapToGlobal(pos))

    def _track_preview_line(self, pos: QPoint) -> None:
        mouse_point = self.getViewBox().mapSceneToView(pos)
        x0, y0 = self.first_click
        x1, y1 = mouse_point.x(), mouse_point.y()
        self.line_end = x1, y1
        self.preview_drawing_item.setData([x0, x1], [y0, y1])
        self.preview_drawing_item.show()

    def _track_rectangle_size(self, pos: QPoint) -> None:
        mouse = self.getViewBox().mapSceneToView(pos)
        x0, y0 = self.first_click
        x1, y1 = mouse.x(), mouse.y()

        rect_pos = (min(x0, x1), min(y0, y1))
        size = (abs(x1 - x0), abs(y1 - y0))
        self.preview_drawing_item.setPos(rect_pos)
        self.preview_drawing_item.setSize(size)
        self.preview_drawing_item.show()

    def _update_fluid_line_pressure_tip(self, scene_pos: QPoint) -> None:
        vb = self.getViewBox()
        mouse = vb.mapSceneToView(scene_pos)
        for line in self.all_visible_fluids:
            if self._is_near_line(line, mouse):
                vb.setToolTip(line.build_tip())
                self.fluid_tip_active = True
                return
        if self.fluid_tip_active:
            vb.setToolTip("")
            self.fluid_tip_active = False

    #--------Public API--------

    def add_straight_line_annotation(
        self,
        starting_point: tuple[float, float],
        end_point: tuple[float, float],
        points_are_si: bool = False,
        is_mirrored: bool = False,
        uuid: str = "",
        ) -> None:
        """Start and end point tuples are in order x and y values."""

        # Create the LineAnnotation visible on the chart
        new_line = LineAnnot(
            parent=self,
            signals=self.signals,
            starting_point=starting_point,
            end_point=end_point,
            points_are_si=points_are_si,
            )
        new_line.is_mirrored = is_mirrored

        # Match the uuid of the original line
        if new_line.is_mirrored and uuid != "":
            new_line.id = uuid

        self.addItem(new_line)
        self.all_lines.append(new_line)
        new_line.refresh_geometry()

        # Add a StraightLineAnnotation for persistence on the AnalysisView
        to_save = StraightLineAnnotation(
            start_si=new_line.starting_point,
            end_si=new_line.end_point,
            color=str(new_line.color),
            chart_id=self.chart_id,
            line_id=new_line.id,
            )
        self.view.annotations.append(to_save)
        self.project.mark_modified()

    def convert_pressure_to_xs_pressure(
        self,
        pressure: float,
        depth: float,
        ) -> float | None:
        ref_fluid = self.view.sidebar.ref_fluid
        if ref_fluid is None:
            return None

        gradient = ref_fluid.gradient_si
        zpd = ref_fluid.zero_pressure_depth_si
        expected_p = (depth - zpd) * gradient
        return pressure - expected_p

    def convert_xs_pressure_to_pressure(
        self,
        xs_pressure: float,
        depth: float,
        ) -> float | None:
        ref_fluid = self.view.sidebar.ref_fluid
        if ref_fluid is None:
            return None

        gradient = ref_fluid.gradient_si
        zpd = ref_fluid.zero_pressure_depth_si
        expected_p = (depth - zpd) * gradient
        return expected_p + xs_pressure

    def create_all_scatter_plot_items(
        self,
        scatter_definitions: list[ScatterSeriesDefinition],
        ) -> None:
        self.all_scatter_plot_items.clear()

        x_si = pd.to_numeric(self.df[self.x_axis], errors="coerce").to_numpy(dtype=float)
        y_si = pd.to_numeric(
            self.df[CANONICAL_VERTICAL_DEPTH], errors="coerce"
            ).to_numpy(dtype=float)

        x = convert_array_to_user_units(
            x_si,
            self.x_quantity_key,
            self.x_unit,
            )
        y = convert_array_to_user_units(
            y_si,
            "length",
            self.y_unit,
            )

        for scatter in scatter_definitions:
            xs = x[scatter.mask.to_numpy()]
            ys = y[scatter.mask.to_numpy()]
            finite = np.isfinite(xs) & np.isfinite(ys)
            if not np.any(finite):
                continue
            
            new_scatter_item = ScatterItemKD(
                x=xs,
                y=ys,
                symbol=scatter.symbol,
                size=8,
                brush=pg.mkBrush("white"),
                pen=pg.mkPen(scatter.color, width=2),
                hoverable=True,
                tip=self._point_tip,
                name=scatter.name,
                data=scatter,
                )
            self.all_scatter_plot_items.append(new_scatter_item)

    def enter_add_text(self) -> None:
        pass

    def enter_draw_arrow(self) -> None:
        pass

    def enter_draw_circle(self) -> None:
        pass

    def enter_draw_square(self) -> None:
        self._clear_draw_preview_item()
        self.draw_tool = self.TOOL_SQUARE

    def enter_draw_straight_line(self) -> None:
        self._clear_draw_preview_item()
        self.draw_tool = self.TOOL_LINE

    def refresh_self(self) -> None:
        self.can_emit_y_range = False
        vb = self.getViewBox()
         
        # Avoid axis range changes during clear and rebuild, to stop syncing during paint operations
        with QSignalBlocker(self):
            self.clear()
            self._paint_all_scatter_items()
            self._paint_all_lines()
            self._paint_all_fluids()
            self._paint_all_rectangles()

        # Keep axes manual so pan works in X and Y; reopen Y-sync gate after paint
        vb.enableAutoRange(x=False, y=False)
        self.can_emit_y_range = True
