"""
Trace management utilities for plotly figures.

This module provides utilities for managing traces in plotly figures,
including validation, selection, filtering, and update operations.
"""

from copy import deepcopy
from collections import OrderedDict
from functools import reduce

from _plotly_utils.utils import _get_int_type


class TraceManager:
    """
    Manager for trace-related operations in a figure.

    This class encapsulates trace validation, selection, filtering,
    and update logic.
    """

    def __init__(self, data_validator=None):
        """
        Initialize the trace manager.

        Parameters
        ----------
        data_validator : Validator or None
            Validator for trace data
        """
        self._data_validator = data_validator
        self._data_objs = []
        self._data = []
        self._data_defaults = []

    @property
    def data_objs(self):
        """Get the list of trace objects."""
        return self._data_objs

    @data_objs.setter
    def data_objs(self, value):
        """Set the list of trace objects."""
        self._data_objs = value

    @property
    def data(self):
        """Get the list of trace property dicts."""
        return self._data

    @data.setter
    def data(self, value):
        """Set the list of trace property dicts."""
        self._data = value

    @property
    def data_defaults(self):
        """Get the list of trace defaults dicts."""
        return self._data_defaults

    @data_defaults.setter
    def data_defaults(self, value):
        """Set the list of trace defaults dicts."""
        self._data_defaults = value

    @property
    def data_validator(self):
        """Get the data validator."""
        return self._data_validator

    @data_validator.setter
    def data_validator(self, value):
        """Set the data validator."""
        self._data_validator = value

    def validate_traces(self, data, skip_invalid=False, validate=True):
        """
        Validate and coerce trace data.

        Parameters
        ----------
        data : any
            Trace data to validate
        skip_invalid : bool
            Whether to skip invalid properties
        validate : bool
            Whether to perform validation

        Returns
        -------
        list
            Validated trace objects
        """
        if self._data_validator is None:
            return data

        return self._data_validator.validate_coerce(
            data, skip_invalid=skip_invalid, _validate=validate
        )

    def add_traces(self, traces, parent=None):
        """
        Add traces to the manager.

        Parameters
        ----------
        traces : list
            List of trace objects to add
        parent : BaseFigure or None
            Parent figure to reparent traces to
        """
        for ind, new_trace in enumerate(traces):
            new_trace._trace_ind = ind + len(self._data_objs)

        new_traces_data = [deepcopy(trace._props) for trace in traces]

        if parent is not None:
            for trace in traces:
                trace._parent = parent
                trace._orphan_props.clear()

        self._data.extend(new_traces_data)
        self._data_defaults = self._data_defaults + [{} for _ in traces]
        self._data_objs = self._data_objs + traces

    def remove_traces(self, trace_indices, parent=None):
        """
        Remove traces by indices.

        Parameters
        ----------
        trace_indices : list of int
            Indices of traces to remove
        parent : BaseFigure or None
            Parent figure to unparent traces from
        """
        for i in sorted(trace_indices, reverse=True):
            if parent is not None and i < len(self._data_objs):
                old_trace = self._data_objs[i]
                old_trace._orphan_props.update(deepcopy(old_trace._props))
                old_trace._parent = None
                old_trace._trace_ind = None

            del self._data[i]
            del self._data_defaults[i]
            del self._data_objs[i]

    def reorder_traces(self, current_inds, new_inds):
        """
        Reorder traces according to new indices.

        Parameters
        ----------
        current_inds : list of int
            Current indices
        new_inds : list of int
            New indices
        """
        moving_traces_data = []
        for ci in reversed(current_inds):
            moving_traces_data.insert(0, self._data[ci])
            del self._data[ci]

        new_inds_sorted, moving_traces_data = zip(
            *sorted(zip(new_inds, moving_traces_data))
        )

        for ni, trace_data in zip(new_inds_sorted, moving_traces_data):
            self._data.insert(ni, trace_data)

        self._data_defaults = [
            _trace
            for i, _trace in sorted(zip(new_inds, self._data_defaults))
        ]

        self._data_objs = [
            _trace
            for i, _trace in sorted(zip(new_inds, self._data_objs))
        ]

        for trace_ind, trace in enumerate(self._data_objs):
            trace._trace_ind = trace_ind

    def update_trace_indices(self):
        """Update trace indices after modification."""
        for trace_ind, trace in enumerate(self._data_objs):
            trace._trace_ind = trace_ind


def selector_matches(obj, selector):
    """
    Check if an object matches a selector.

    Parameters
    ----------
    obj : BasePlotlyType
        Object to check
    selector : dict, function, int, str, or None
        Selection criteria

    Returns
    -------
    bool
        True if object matches selector
    """
    if selector is None:
        return True

    if isinstance(selector, str):
        selector = dict(type=selector)

    if isinstance(selector, dict) or isinstance(selector, type(obj)):
        for k in selector:
            if k not in obj:
                return False

            obj_val = obj[k]
            selector_val = selector[k]

            if hasattr(obj_val, 'to_plotly_json'):
                obj_val = obj_val.to_plotly_json()

            if hasattr(selector_val, 'to_plotly_json'):
                selector_val = selector_val.to_plotly_json()

            if obj_val != selector_val:
                return False
        return True
    elif callable(selector):
        return selector(obj)
    else:
        raise TypeError(
            "selector must be dict or a function "
            "accepting a graph object returning a boolean."
        )


def filter_by_selector(objects, funcs, selector):
    """
    Filter objects by selector and filter functions.

    Parameters
    ----------
    objects : iterable
        Objects to filter
    funcs : list of callable
        Filter functions
    selector : any
        Selector to apply

    Returns
    -------
    iterator
        Filtered objects
    """
    if not isinstance(selector, int):
        funcs.append(lambda obj: selector_matches(obj, selector))

    def _filt(last, f):
        return filter(f, last)

    filtered_objects = reduce(_filt, funcs, objects)

    if isinstance(selector, int):
        return iter([list(filtered_objects)[selector]])

    return filtered_objects


def generator(i):
    """
    Cast an iterator to a generator.

    Parameters
    ----------
    i : iterator
        Iterator to cast

    Yields
    ------
    any
        Items from the iterator
    """
    for x in i:
        yield x


def build_dispatch_plan(key_path_strs):
    """
    Build a dispatch plan for key path strings.

    A dispatch plan is a dict from path tuples to sets of descendant tuples.

    Parameters
    ----------
    key_path_strs : list of str
        List of key path strings

    Returns
    -------
    dict
        Dispatch plan mapping path tuples to sets of descendant tuples
    """
    from plotly._param_utils import str_to_dict_path

    dispatch_plan = {}

    for key_path_str in key_path_strs:
        key_path = str_to_dict_path(key_path_str)
        key_path_so_far = ()
        keys_left = key_path

        for next_key in key_path:
            if key_path_so_far not in dispatch_plan:
                dispatch_plan[key_path_so_far] = set()

            to_add = [keys_left[: i + 1] for i in range(len(keys_left))]
            dispatch_plan[key_path_so_far].update(to_add)

            key_path_so_far = key_path_so_far + (next_key,)
            keys_left = keys_left[1:]

    return dispatch_plan


def is_key_path_compatible(key_path_str, plotly_obj):
    """
    Check if a key path is compatible with a plotly object.

    Parameters
    ----------
    key_path_str : str
        Key path string
    plotly_obj : BasePlotlyType
        Plotly object to check against

    Returns
    -------
    bool
        True if key path is compatible
    """
    from plotly._param_utils import str_to_dict_path

    key_path_tuple = str_to_dict_path(key_path_str)

    if isinstance(key_path_tuple[-1], int):
        key_path_tuple = key_path_tuple[:-1]

    return key_path_tuple in plotly_obj


def perform_restyle(data_list, restyle_data, trace_indexes):
    """
    Perform a restyle operation on trace data.

    Parameters
    ----------
    data_list : list of dict
        List of trace property dicts
    restyle_data : dict
        Restyle specification
    trace_indexes : list of int
        Trace indexes to apply restyle to

    Returns
    -------
    dict
        Subset of restyle_data that resulted in changes
    """
    from plotly._param_utils import set_in, Undefined

    restyle_changes = {}

    for key_path_str, v in restyle_data.items():
        any_vals_changed = False
        for i, trace_ind in enumerate(trace_indexes):
            if trace_ind >= len(data_list):
                raise ValueError(
                    "Trace index {trace_ind} out of range".format(
                        trace_ind=trace_ind
                    )
                )

            trace_v = v[i % len(v)] if isinstance(v, list) else v

            if trace_v is not Undefined:
                val_changed = set_in(data_list[trace_ind], key_path_str, trace_v)
                any_vals_changed = any_vals_changed or val_changed

        if any_vals_changed:
            restyle_changes[key_path_str] = v

    return restyle_changes


def normalize_rows_cols_params(rows, cols, secondary_ys, num_traces):
    """
    Normalize rows, cols, and secondary_ys parameters.

    Parameters
    ----------
    rows : int, list, or None
        Row specification
    cols : int, list, or None
        Column specification
    secondary_ys : bool, list, or None
        Secondary y specification
    num_traces : int
        Number of traces

    Returns
    -------
    tuple
        (normalized_rows, normalized_cols, normalized_secondary_ys)
    """
    int_type = _get_int_type()

    if isinstance(rows, int_type):
        rows = [rows] * num_traces

    if isinstance(cols, int_type):
        cols = [cols] * num_traces

    if secondary_ys is not None and rows is None:
        rows = [1] * len(secondary_ys)
        cols = rows
    elif secondary_ys is None and rows is not None:
        secondary_ys = [None] * len(rows)

    return rows, cols, secondary_ys
