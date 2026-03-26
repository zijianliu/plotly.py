"""
Layout management utilities for plotly figures.

This module provides utilities for managing layout in plotly figures,
including initialization, updates, template handling, and annotation-like
element management.
"""

from copy import deepcopy


class LayoutManager:
    """
    Manager for layout-related operations in a figure.

    This class encapsulates layout initialization, update, and
    template handling logic.
    """

    def __init__(self, layout_validator=None):
        """
        Initialize the layout manager.

        Parameters
        ----------
        layout_validator : Validator or None
            Validator for layout data
        """
        self._layout_validator = layout_validator
        self._layout_obj = None
        self._layout = {}
        self._layout_defaults = {}

    @property
    def layout_obj(self):
        """Get the layout object."""
        return self._layout_obj

    @layout_obj.setter
    def layout_obj(self, value):
        """Set the layout object."""
        self._layout_obj = value

    @property
    def layout(self):
        """Get the layout property dict."""
        return self._layout

    @layout.setter
    def layout(self, value):
        """Set the layout property dict."""
        self._layout = value

    @property
    def layout_defaults(self):
        """Get the layout defaults dict."""
        return self._layout_defaults

    @layout_defaults.setter
    def layout_defaults(self, value):
        """Set the layout defaults dict."""
        self._layout_defaults = value

    @property
    def layout_validator(self):
        """Get the layout validator."""
        return self._layout_validator

    @layout_validator.setter
    def layout_validator(self, value):
        """Set the layout validator."""
        self._layout_validator = value

    def validate_layout(self, layout, skip_invalid=False, validate=True):
        """
        Validate and coerce layout data.

        Parameters
        ----------
        layout : any
            Layout data to validate
        skip_invalid : bool
            Whether to skip invalid properties
        validate : bool
            Whether to perform validation

        Returns
        -------
        Layout
            Validated layout object
        """
        if self._layout_validator is None:
            return layout

        return self._layout_validator.validate_coerce(
            layout, skip_invalid=skip_invalid, _validate=validate
        )

    def initialize_layout(self, layout_obj, parent=None):
        """
        Initialize layout with a layout object.

        Parameters
        ----------
        layout_obj : Layout
            Layout object to initialize with
        parent : BaseFigure or None
            Parent figure to reparent layout to
        """
        self._layout = deepcopy(layout_obj._props)
        self._layout_obj = layout_obj

        if parent is not None:
            layout_obj._orphan_props.clear()
            layout_obj._parent = parent

    def update_layout(self, new_layout, parent=None):
        """
        Update layout with a new layout object.

        Parameters
        ----------
        new_layout : Layout
            New layout object
        parent : BaseFigure or None
            Parent figure to reparent layout to
        """
        new_layout_data = deepcopy(new_layout._props)

        if self._layout_obj is not None and parent is not None:
            old_layout_data = deepcopy(self._layout_obj._props)
            self._layout_obj._orphan_props.update(old_layout_data)
            self._layout_obj._parent = None

        self._layout = new_layout_data
        new_layout._parent = parent
        new_layout._orphan_props.clear()
        self._layout_obj = new_layout

    def initialize_template(self, allow_disable_validation=True, validate=True):
        """
        Initialize the default template for layout.

        Parameters
        ----------
        allow_disable_validation : bool
            Whether to allow disabling validation
        validate : bool
            Whether to perform validation
        """
        import plotly.io as pio

        if self._layout_obj is None:
            return

        if self._layout_obj._props.get("template", None) is None:
            if pio.templates.default is not None:
                if allow_disable_validation:
                    self._layout_obj._validate = False
                try:
                    from plotly.basedatatypes import BasePlotlyType

                    if isinstance(pio.templates.default, BasePlotlyType):
                        template_object = pio.templates.default
                    else:
                        template_object = pio.templates[pio.templates.default]
                    self._layout_obj.template = template_object
                finally:
                    self._layout_obj._validate = validate


def perform_relayout(layout_dict, relayout_data):
    """
    Perform a relayout operation on layout data.

    Parameters
    ----------
    layout_dict : dict
        Layout property dict
    relayout_data : dict
        Relayout specification

    Returns
    -------
    dict
        Subset of relayout_data that resulted in changes
    """
    from plotly._param_utils import set_in

    relayout_changes = {}

    for key_path_str, v in relayout_data.items():
        val_changed = set_in(layout_dict, key_path_str, v)

        if val_changed:
            relayout_changes[key_path_str] = v

    return relayout_changes


def add_annotation_like(
    layout,
    prop_singular,
    prop_plural,
    new_obj,
    row=None,
    col=None,
    secondary_y=None,
    grid_ref=None,
    exclude_empty_subplots=False,
):
    """
    Add an annotation-like element to layout.

    This is a helper for adding annotations, shapes, and images.

    Parameters
    ----------
    layout : Layout
        Figure layout
    prop_singular : str
        Singular property name (e.g., 'annotation')
    prop_plural : str
        Plural property name (e.g., 'annotations')
    new_obj : BasePlotlyType
        Object to add
    row : int or None
        Subplot row
    col : int or None
        Subplot column
    secondary_y : bool or None
        Whether to use secondary y-axis
    grid_ref : list or None
        Grid reference
    exclude_empty_subplots : bool
        Whether to exclude empty subplots

    Returns
    -------
    Layout
        The layout object
    """
    if row is not None and col is None:
        raise ValueError(
            "Received row parameter but not col.\n"
            "row and col must be specified together"
        )
    elif col is not None and row is None:
        raise ValueError(
            "Received col parameter but not row.\n"
            "row and col must be specified together"
        )

    if row is not None:
        if grid_ref is None:
            raise ValueError("grid_ref is required when row/col are specified")

        if row > len(grid_ref):
            raise IndexError(
                "row index %d out-of-bounds, row index must be between 1 and %d, inclusive."
                % (row, len(grid_ref))
            )
        if col > len(grid_ref[row - 1]):
            raise IndexError(
                "column index %d out-of-bounds, "
                "column index must be between 1 and %d, inclusive."
                % (row, len(grid_ref[row - 1]))
            )
        refs = grid_ref[row - 1][col - 1]
        if not refs:
            raise ValueError(
                "No subplot found at position ({r}, {c})".format(r=row, c=col)
            )

        if refs[0].subplot_type != "xy":
            raise ValueError(
                """
Cannot add {prop_singular} to subplot at position ({r}, {c}) because subplot
is of type {subplot_type}.""".format(
                    prop_singular=prop_singular,
                    r=row,
                    c=col,
                    subplot_type=refs[0].subplot_type,
                )
            )

        if (
            new_obj.yref is None
            or new_obj.yref == "y"
            or "paper" in new_obj.yref
            or "domain" in new_obj.yref
        ):
            if len(refs) == 1 and secondary_y:
                raise ValueError(
                    """
Cannot add {prop_singular} to secondary y-axis of subplot at position ({r}, {c})
because subplot does not have a secondary y-axis""".format(
                        prop_singular=prop_singular, r=row, c=col
                    )
                )
            if secondary_y:
                xaxis, yaxis = refs[1].layout_keys
            else:
                xaxis, yaxis = refs[0].layout_keys
            xref, yref = xaxis.replace("axis", ""), yaxis.replace("axis", "")
        else:
            yref = new_obj.yref
            xaxis = refs[0].layout_keys[0]
            xref = xaxis.replace("axis", "")

        def _add_domain(ax_letter, new_axref):
            axref = ax_letter + "ref"
            if axref in new_obj._props.keys() and "domain" in new_obj[axref]:
                new_axref += " domain"
            return new_axref

        xref, yref = map(lambda t: _add_domain(*t), zip(["x", "y"], [xref, yref]))
        new_obj.update(xref=xref, yref=yref)

    layout[prop_plural] += (new_obj,)
    new_obj.update(xref=None, yref=None)

    return layout


def build_axis_spanning_shape(
    shape_type,
    position,
    row=None,
    col=None,
    secondary_y=None,
    annotation=None,
    annotation_position=None,
    exclude_empty_subplots=True,
    **kwargs
):
    """
    Build a shape that spans an axis (hline, vline, hrect, vrect).

    Parameters
    ----------
    shape_type : str
        Type of shape ('hline', 'vline', 'hrect', 'vrect')
    position : float or tuple
        Position value(s) for the shape
    row : int or None
        Subplot row
    col : int or None
        Subplot column
    secondary_y : bool or None
        Whether to use secondary y-axis
    annotation : dict or None
        Annotation to add with the shape
    annotation_position : str or None
        Position for the annotation
    exclude_empty_subplots : bool
        Whether to exclude empty subplots
    **kwargs : dict
        Additional shape properties

    Returns
    -------
    dict
        Shape specification dict
    """
    shape = dict(type='line' if shape_type in ['hline', 'vline'] else 'rect')

    if shape_type == 'hline':
        shape['y0'] = position
        shape['y1'] = position
        shape['x0'] = 0
        shape['x1'] = 1
        shape['xref'] = 'paper'
    elif shape_type == 'vline':
        shape['x0'] = position
        shape['x1'] = position
        shape['y0'] = 0
        shape['y1'] = 1
        shape['yref'] = 'paper'
    elif shape_type == 'hrect':
        shape['y0'] = position[0]
        shape['y1'] = position[1]
        shape['x0'] = 0
        shape['x1'] = 1
        shape['xref'] = 'paper'
    elif shape_type == 'vrect':
        shape['x0'] = position[0]
        shape['x1'] = position[1]
        shape['y0'] = 0
        shape['y1'] = 1
        shape['yref'] = 'paper'

    shape.update(kwargs)

    return shape


def get_annotation_like_filters(row, col, secondary_y, grid_ref):
    """
    Build filter functions for annotation-like elements.

    Parameters
    ----------
    row : int or None
        Row filter
    col : int or None
        Column filter
    secondary_y : bool or None
        Secondary y filter
    grid_ref : list
        Grid reference

    Returns
    -------
    tuple
        (xref_to_col, yref_to_row, yref_to_secondary_y, filter_functions)
    """
    xref_to_col = {}
    yref_to_row = {}
    yref_to_secondary_y = {}

    if isinstance(row, int) or isinstance(col, int) or secondary_y is not None:
        for r, subplot_row in enumerate(grid_ref):
            for c, subplot_refs in enumerate(subplot_row):
                if not subplot_refs:
                    continue

                for i, subplot_ref in enumerate(subplot_refs):
                    if subplot_ref.subplot_type == "xy":
                        is_secondary_y = i == 1
                        xaxis, yaxis = subplot_ref.layout_keys
                        xref = xaxis.replace("axis", "")
                        yref = yaxis.replace("axis", "")
                        xref_to_col[xref] = c + 1
                        yref_to_row[yref] = r + 1
                        yref_to_secondary_y[yref] = is_secondary_y

    def _filter_row(obj):
        return (row is None) or (yref_to_row.get(obj.yref, None) == row)

    def _filter_col(obj):
        return (row is None) or (xref_to_col.get(obj.xref, None) == col)

    def _filter_sec_y(obj):
        return (secondary_y is None) or (
            yref_to_secondary_y.get(obj.yref, None) == secondary_y
        )

    return xref_to_col, yref_to_row, yref_to_secondary_y, [_filter_row, _filter_col, _filter_sec_y]
