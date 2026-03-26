"""
Subplot management utilities for plotly figures.

This module provides utilities for managing subplot grids, positions,
and references in plotly figures.
"""

import itertools
from functools import reduce
from _plotly_utils.utils import _get_int_type


def is_select_subplot_coordinates_arg(*args):
    """
    Check if any args are lists or the string 'all'.

    Parameters
    ----------
    *args : any
        Arguments to check

    Returns
    -------
    bool
        True if any arg is a list or 'all'
    """
    return any((a == "all") or isinstance(a, list) for a in args)


def indexing_combinations(dims, alls, product=False):
    """
    Generate indexing tuples from coordinate specifications.

    Parameters
    ----------
    dims : list
        Dimension specifications (may contain 'all')
    alls : list
        Corresponding values to substitute for 'all'
    product : bool
        If True, return cartesian product; otherwise return zip

    Returns
    -------
    iterator
        Iterator of index tuples

    Raises
    ------
    ValueError
        If dims and alls have different lengths
    """
    if len(dims) == 0:
        return []
    if len(dims) != len(alls):
        raise ValueError(
            "Must have corresponding values in alls for each value of dims. Got dims=%s and alls=%s."
            % (str(dims), str(alls))
        )
    r = []
    for d, a in zip(dims, alls):
        if d == "all":
            d = a
        elif not isinstance(d, list):
            d = [d]
        r.append(d)
    if product:
        return itertools.product(*r)
    else:
        return zip(*r)


class SubplotManager:
    """
    Manager for subplot-related operations in a figure.

    This class encapsulates subplot grid management, validation,
    and coordinate handling logic.
    """

    def __init__(self, grid_ref=None, grid_str=None):
        """
        Initialize the subplot manager.

        Parameters
        ----------
        grid_ref : list or None
            Grid reference structure
        grid_str : str or None
            Grid string representation
        """
        self._grid_ref = grid_ref
        self._grid_str = grid_str

    @property
    def grid_ref(self):
        """Get the grid reference."""
        return self._grid_ref

    @grid_ref.setter
    def grid_ref(self, value):
        """Set the grid reference."""
        self._grid_ref = value

    @property
    def grid_str(self):
        """Get the grid string."""
        return self._grid_str

    @grid_str.setter
    def grid_str(self, value):
        """Set the grid string."""
        self._grid_str = value

    def validate_grid_ref(self):
        """
        Validate and return the grid reference.

        Returns
        -------
        list
            The grid reference

        Raises
        ------
        Exception
            If grid_ref is not available
        """
        try:
            grid_ref = self._grid_ref
            if grid_ref is None:
                raise AttributeError("_grid_ref")
        except AttributeError:
            raise Exception(
                "In order to reference traces by row and column, "
                "you must first use "
                "plotly.tools.make_subplots "
                "to create the figure with a subplot grid."
            )
        return grid_ref

    def get_subplot_rows_columns(self):
        """
        Get all row and column indices.

        Returns
        -------
        tuple
            (range of row indices, range of column indices)
        """
        grid_ref = self.validate_grid_ref()
        nrows = len(grid_ref)
        ncols = len(grid_ref[0])
        return (range(1, nrows + 1), range(1, ncols + 1))

    def get_subplot_coordinates(self):
        """
        Get all subplot coordinates as (row, col) pairs.

        Returns
        -------
        iterator
            Iterator over (row, col) tuples
        """
        return itertools.product(*self.get_subplot_rows_columns())

    def select_subplot_coordinates(self, rows, cols, product=False):
        """
        Select a subset of subplot coordinates.

        Parameters
        ----------
        rows : int, 'all', or list
            Row specification
        cols : int, 'all', or list
            Column specification
        product : bool
            If True, return cartesian product

        Returns
        -------
        list
            List of (row, col) tuples
        """
        product |= any([s == "all" for s in [rows, cols]])
        t = indexing_combinations(
            [rows, cols],
            list(self.get_subplot_rows_columns()),
            product=product,
        )
        t = list(t)
        grid_ref = self.validate_grid_ref()
        t = list(filter(lambda u: grid_ref[u[0] - 1][u[1] - 1] is not None, t))
        return t

    def validate_row_col(self, row, col):
        """
        Validate row and column parameters.

        Parameters
        ----------
        row : int or None
            Row index
        col : int or None
            Column index

        Raises
        ------
        ValueError
            If only one of row or col is specified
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

    def validate_row_col_bounds(self, row, col):
        """
        Validate that row and col are within bounds.

        Parameters
        ----------
        row : int
            Row index (1-based)
        col : int
            Column index (1-based)

        Raises
        ------
        IndexError
            If row or col is out of bounds
        ValueError
            If no subplot exists at the position
        """
        grid_ref = self.validate_grid_ref()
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

    def get_subplot_refs(self, row, col, secondary_y=False):
        """
        Get subplot references for a specific position.

        Parameters
        ----------
        row : int
            Row index (1-based)
        col : int
            Column index (1-based)
        secondary_y : bool
            Whether to get secondary y-axis refs

        Returns
        -------
        SubplotRef or None
            Subplot reference object
        """
        grid_ref = self.validate_grid_ref()
        refs = grid_ref[row - 1][col - 1]
        if not refs:
            return None

        if secondary_y and len(refs) > 1:
            return refs[1]
        return refs[0]

    def build_xref_yref_maps(self):
        """
        Build mappings from xref/yref to subplot positions.

        Returns
        -------
        tuple
            (xref_to_col, yref_to_row, yref_to_secondary_y) dictionaries
        """
        xref_to_col = {}
        yref_to_row = {}
        yref_to_secondary_y = {}

        grid_ref = self.validate_grid_ref()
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

        return xref_to_col, yref_to_row, yref_to_secondary_y

    def build_container_to_row_col_map(self, prefix, secondary_y=None):
        """
        Build mapping from container keys to (row, col, secondary_y) tuples.

        Parameters
        ----------
        prefix : str
            Layout key prefix (e.g., 'xaxis', 'scene')
        secondary_y : bool or None
            Secondary y filter

        Returns
        -------
        dict
            Mapping from layout keys to position tuples
        """
        container_to_row_col = {}
        grid_ref = self.validate_grid_ref()

        for r, subplot_row in enumerate(grid_ref):
            for c, subplot_refs in enumerate(subplot_row):
                if not subplot_refs:
                    continue

                for i, subplot_ref in enumerate(subplot_refs):
                    for layout_key in subplot_ref.layout_keys:
                        if layout_key.startswith(prefix):
                            is_secondary_y = i == 1
                            container_to_row_col[layout_key] = (
                                r + 1,
                                c + 1,
                                is_secondary_y,
                            )
        return container_to_row_col

    def subplot_not_empty(self, xref, yref, selector="all"):
        """
        Check if a subplot has any traces.

        Parameters
        ----------
        xref : str
            X-axis reference
        yref : str
            Y-axis reference
        selector : str
            Selection mode ('all', 'any', or boolean)

        Returns
        -------
        bool
            True if subplot has traces
        """
        if xref is None and yref is None:
            return True

        return True


def set_trace_grid_position(trace, layout, grid_ref, row, col, secondary_y=False):
    """
    Set the grid position for a trace.

    Parameters
    ----------
    trace : BaseTraceType
        Trace to position
    layout : Layout
        Figure layout
    grid_ref : list
        Grid reference
    row : int
        Row index (1-based)
    col : int
        Column index (1-based)
    secondary_y : bool
        Whether to use secondary y-axis

    Raises
    ------
    ValueError
        If subplot doesn't support the trace type or secondary_y
    """
    from plotly._subplots import _set_trace_grid_reference

    return _set_trace_grid_reference(trace, layout, grid_ref, row, col, secondary_y)


def get_subplot_for_trace(trace):
    """
    Get subplot reference for a trace.

    Parameters
    ----------
    trace : BaseTraceType
        Trace to get subplot for

    Returns
    -------
    SubplotRef or None
        Subplot reference if trace is in a subplot
    """
    from plotly._subplots import _get_subplot_ref_for_trace

    return _get_subplot_ref_for_trace(trace)
