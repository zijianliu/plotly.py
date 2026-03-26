"""
Parameter handling utilities for plotly figure construction.

This module provides utilities for parsing, validating, and manipulating
parameter paths and values in plotly figure objects.
"""

from functools import reduce
from _plotly_utils.utils import (
    _get_int_type,
    split_multichar,
    split_string_positions,
    display_string_positions,
    chomp_empty_strings,
)
from _plotly_utils.exceptions import PlotlyKeyError


Undefined = object()


def len_dict_item(item):
    """
    Compute the string length of a dictionary path item.

    Because a parsed dict path is a tuple containing strings or integers,
    to know the length of the resulting string when printing we might need
    to convert to a string before calling len on it.

    Parameters
    ----------
    item : str or int
        A path element that may be a string or integer

    Returns
    -------
    int
        The length of the item when converted to a string

    Raises
    ------
    ValueError
        If the item is neither string-like nor an integer
    """
    try:
        return len(item)
    except TypeError:
        try:
            return len("%d" % (item,))
        except TypeError:
            raise ValueError(
                "Cannot find string length of an item that is not string-like nor an integer."
            )


def str_to_dict_path_full(key_path_str):
    """
    Convert a key path string into a tuple of key path elements.

    Parameters
    ----------
    key_path_str : str
        Key path string, where nested keys are joined on '.' characters
        and array indexes are specified using brackets (e.g. 'foo.bar[1]')

    Returns
    -------
    tuple
        A tuple of (key_path_tuple, element_indices)
        - key_path_tuple: tuple of str or int elements
        - element_indices: tuple of int indices marking the beginning of each element
    """
    if len(key_path_str):
        key_path2 = split_multichar([key_path_str], list(".[]"))
        key_path3 = []
        underscore_props = BaseFigureProxy._valid_underscore_properties if hasattr(BaseFigureProxy, '_valid_underscore_properties') else {}

        def _make_hyphen_key(key):
            if "_" in key[1:]:
                for under_prop, hyphen_prop in underscore_props.items():
                    key = key.replace(under_prop, hyphen_prop)
            return key

        def _make_underscore_key(key):
            return key.replace("-", "_")

        key_path2b = list(map(_make_hyphen_key, key_path2))

        def _split_and_chomp(s):
            if not len(s):
                return s
            s_split = split_multichar([s], list("_"))
            s_chomped = chomp_empty_strings(s_split, "_", reverse=True)
            return s_chomped

        key_path2c = list(
            reduce(
                lambda x, y: x + y if isinstance(y, list) else x + [y],
                map(_split_and_chomp, key_path2b),
                [],
            )
        )

        key_path2d = list(map(_make_underscore_key, key_path2c))
        all_elem_idcs = tuple(split_string_positions(list(key_path2d)))
        key_elem_pairs = list(filter(lambda t: len(t[1]), enumerate(key_path2d)))
        key_path3 = [x for _, x in key_elem_pairs]
        elem_idcs = [all_elem_idcs[i] for i, _ in key_elem_pairs]

        for i in range(len(key_path3)):
            try:
                key_path3[i] = int(key_path3[i])
            except ValueError:
                pass
    else:
        key_path3 = []
        elem_idcs = []

    return (tuple(key_path3), elem_idcs)


def remake_path_from_tuple(props):
    """
    Reconstruct a path string from a tuple of properties.

    Parameters
    ----------
    props : tuple
        Tuple of property names (str) and/or indices (int)

    Returns
    -------
    str
        The reconstructed path string
    """
    if len(props) == 0:
        return ""

    def _add_square_brackets_to_number(n):
        if isinstance(n, int):
            return "[%d]" % (n,)
        return n

    def _prepend_dot_if_not_number(s):
        if not s.startswith("["):
            return "." + s
        return s

    props_all_str = list(map(_add_square_brackets_to_number, props))
    props_w_underscore = props_all_str[:1] + list(
        map(_prepend_dot_if_not_number, props_all_str[1:])
    )
    return "".join(props_w_underscore)


def check_path_in_prop_tree(obj, path, error_cast=None):
    """
    Check if a path exists in a property tree and return any error.

    Parameters
    ----------
    obj : object
        The object in which the first property is looked up
    path : str or tuple
        The path that will be split into properties to be looked up
    error_cast : type or None
        If provided, cast any exception to this type

    Returns
    -------
    Exception or None
        An exception object if the path is invalid, None otherwise
    """
    if isinstance(path, tuple):
        path = remake_path_from_tuple(path)
    prop, prop_idcs = str_to_dict_path_full(path)
    prev_objs = []
    for i, p in enumerate(prop):
        arg = ""
        prev_objs.append(obj)
        try:
            obj = obj[p]
        except (ValueError, KeyError, IndexError, TypeError) as e:
            arg = e.args[0]
            if issubclass(e.__class__, TypeError):
                if i > 0:
                    validator = prev_objs[i - 1]._get_validator(prop[i - 1])
                    arg += """

Invalid value received for the '{plotly_name}' property of {parent_name}

{description}""".format(
                        parent_name=validator.parent_name,
                        plotly_name=validator.plotly_name,
                        description=validator.description(),
                    )
                disp_i = max(i - 1, 0)
                dict_item_len = len_dict_item(prop[disp_i])
                trailing_underscores = ""
                if prop[i][0] == "_":
                    trailing_underscores = " and path has trailing underscores"
                if (trailing_underscores != "") and (disp_i != i):
                    dict_item_len += len_dict_item(prop[i])
                arg += """

Property does not support subscripting%s:
%s
%s""" % (
                    trailing_underscores,
                    path,
                    display_string_positions(
                        prop_idcs, disp_i, length=dict_item_len, char="^"
                    ),
                )
            else:
                arg += """
Bad property path:
%s
%s""" % (
                    path,
                    display_string_positions(
                        prop_idcs, i, length=len_dict_item(prop[i]), char="^"
                    ),
                )
            if isinstance(e, KeyError):
                e = PlotlyKeyError()
            if error_cast is not None:
                e = error_cast()
            e.args = (arg,)
            return e
    return None


def str_to_dict_path(key_path_str):
    """
    Convert a key path string into a tuple of key path elements.

    This is a simplified version that returns just the path tuple.

    Parameters
    ----------
    key_path_str : str or tuple
        Key path string or already-converted tuple

    Returns
    -------
    tuple
        Tuple of str or int elements
    """
    if (
        isinstance(key_path_str, str)
        and "." not in key_path_str
        and "[" not in key_path_str
        and "_" not in key_path_str
    ):
        return (key_path_str,)
    elif isinstance(key_path_str, tuple):
        return key_path_str
    else:
        return str_to_dict_path_full(key_path_str)[0]


def set_in(d, key_path_str, v):
    """
    Set a value in a nested dict using a key path string.

    Parameters
    ----------
    d : dict
        Input dict to set property in
    key_path_str : str
        Key path string (e.g. 'foo.bar[0]')
    v : any
        New value

    Returns
    -------
    bool
        True if set resulted in modification of dict, False otherwise
    """
    assert isinstance(d, dict)

    key_path = str_to_dict_path(key_path_str)
    val_parent = d

    for kp, key_path_el in enumerate(key_path[:-1]):
        if isinstance(val_parent, list) and isinstance(key_path_el, int):
            while len(val_parent) <= key_path_el:
                val_parent.append(None)

        elif isinstance(val_parent, dict) and key_path_el not in val_parent:
            if isinstance(key_path[kp + 1], int):
                val_parent[key_path_el] = []
            else:
                val_parent[key_path_el] = {}

        val_parent = val_parent[key_path_el]

    last_key = key_path[-1]
    val_changed = False

    if v is Undefined:
        pass
    elif v is None:
        if isinstance(val_parent, dict):
            if last_key in val_parent:
                val_parent.pop(last_key)
                val_changed = True
        elif isinstance(val_parent, list):
            if isinstance(last_key, int) and 0 <= last_key < len(val_parent):
                val_parent[last_key] = None
                val_changed = True
        else:
            raise ValueError(
                """
Cannot remove element of type {typ} at location {raw_key}""".format(
                    typ=type(val_parent), raw_key=key_path_str
                )
            )
    else:
        if isinstance(val_parent, dict):
            if last_key not in val_parent or not vals_equal(val_parent[last_key], v):
                val_parent[last_key] = v
                val_changed = True
        elif isinstance(val_parent, list):
            if isinstance(last_key, int):
                while len(val_parent) <= last_key:
                    val_parent.append(None)

                if not vals_equal(val_parent[last_key], v):
                    val_parent[last_key] = v
                    val_changed = True
        else:
            raise ValueError(
                """
Cannot set element of type {typ} at location {raw_key}""".format(
                    typ=type(val_parent), raw_key=key_path_str
                )
            )
    return val_changed


def vals_equal(v1, v2):
    """
    Compare two values for equality, handling numpy arrays specially.

    Parameters
    ----------
    v1 : any
        First value
    v2 : any
        Second value

    Returns
    -------
    bool
        True if values are equal
    """
    try:
        import numpy as np
        if isinstance(v1, np.ndarray) or isinstance(v2, np.ndarray):
            if isinstance(v1, np.ndarray) and isinstance(v2, np.ndarray):
                return np.array_equal(v1, v2)
            return False
    except ImportError:
        pass

    return v1 == v2


def combine_dicts(dicts):
    """
    Combine multiple dictionaries into one.

    Parameters
    ----------
    dicts : list of dict
        List of dictionaries to combine

    Returns
    -------
    dict
        Combined dictionary
    """
    all_args = dict()
    for d in dicts:
        for k in d:
            all_args[k] = d[k]
    return all_args


def set_property_provided_value(obj, name, arg, provided):
    """
    Initialize a property using the provided value or a value from arguments.

    Parameters
    ----------
    obj : object
        Object to set property on
    name : str
        Property name
    arg : dict
        Arguments dictionary
    provided : any
        Provided value (takes precedence over arg)
    """
    val = arg.pop(name, None)
    val = provided if provided is not None else val
    if val is not None:
        obj[name] = val


def normalize_trace_indexes(trace_indexes, num_traces):
    """
    Normalize trace index specification to a list of integers.

    Parameters
    ----------
    trace_indexes : None, int, or list of int
        Trace index specification
    num_traces : int
        Total number of traces

    Returns
    -------
    list of int
        List of trace indexes
    """
    if trace_indexes is None:
        trace_indexes = list(range(num_traces))
    if not isinstance(trace_indexes, (list, tuple)):
        trace_indexes = [trace_indexes]
    return list(trace_indexes)


def validate_rows_cols(name, n, vals):
    """
    Validate rows/cols parameter for trace addition.

    Parameters
    ----------
    name : str
        Parameter name ('rows' or 'cols')
    n : int
        Expected length
    vals : any
        Values to validate

    Raises
    ------
    ValueError
        If validation fails
    """
    if vals is None:
        pass
    elif isinstance(vals, (list, tuple)):
        if len(vals) != n:
            raise_invalid_rows_cols(name=name, n=n, invalid=vals)

        int_type = _get_int_type()

        if [r for r in vals if not isinstance(r, int_type)]:
            raise_invalid_rows_cols(name=name, n=n, invalid=vals)
    else:
        raise_invalid_rows_cols(name=name, n=n, invalid=vals)


def raise_invalid_rows_cols(name, n, invalid):
    """
    Raise ValueError for invalid rows/cols parameter.

    Parameters
    ----------
    name : str
        Parameter name
    n : int
        Expected length
    invalid : any
        Invalid value received

    Raises
    ------
    ValueError
        Always raises with descriptive message
    """
    rows_err_msg = """
    If specified, the {name} parameter must be a list or tuple of integers
    of length {n} (The number of traces being added)

    Received: {invalid}
    """.format(name=name, n=n, invalid=invalid)

    raise ValueError(rows_err_msg)


class BaseFigureProxy:
    """
    Proxy class to access BaseFigure class attributes without circular imports.
    """
    _valid_underscore_properties = {
        "error_x": "error-x",
        "error_y": "error-y",
        "error_z": "error-z",
        "copy_xstyle": "copy-xstyle",
        "copy_ystyle": "copy-ystyle",
        "copy_zstyle": "copy-zstyle",
        "paper_bgcolor": "paper-bgcolor",
        "plot_bgcolor": "plot-bgcolor",
    }
