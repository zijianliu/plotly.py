"""
Internal utility functions for figure and plotly object construction.

This module contains extracted common logic from basedatatypes.py to improve
modularity and reduce code duplication while maintaining backward compatibility.
"""

from collections import OrderedDict
from copy import deepcopy

__all__ = [
    'init_plotly_object',
    'update_plotly_object',
    'validate_data',
    'validate_layout',
    'validate_frames',
    'process_kwargs',
    'create_batch_edits',
    'reparent_compound_object',
    'unparent_compound_object',
    'reparent_compound_array',
    'unparent_compound_array',
    'set_compound_prop',
    'set_compound_array_prop',
]


# =============================================================================
# Common property handling utilities
# =============================================================================
def init_plotly_object(plotly_obj):
    """
    Initialize a plotly object's properties dict if not already initialized.
    
    Parameters
    ----------
    plotly_obj : BasePlotlyType
        The plotly object to initialize
    """
    if plotly_obj._props is None:
        # Use the object's native initialization method rather than directly setting
        # _props, since _props is a read-only property that delegates to either
        # _orphan_props (for orphaned objects) or parent's props (for child
        # objects in the hierarchy).
        plotly_obj._init_props()


def reparent_compound_object(parent_obj, prop, compound_obj):
    """
    Reparent a compound object to a new parent and clear orphan props.
    
    Parameters
    ----------
    parent_obj : BasePlotlyType
        The parent object
    prop : str
        The property name
    compound_obj : BasePlotlyType
        The compound object to reparent
    """
    if compound_obj is not None:
        compound_obj._parent = parent_obj
        compound_obj._orphan_props.clear()


def unparent_compound_object(compound_obj, current_props):
    """
    Unparent a compound object from its parent and update orphan props.
    
    Parameters
    ----------
    compound_obj : BasePlotlyType
        The compound object to unparent
    current_props : dict
        The current properties dict to update orphan props with
    """
    if compound_obj is not None:
        if current_props is not None:
            compound_obj._orphan_props.update(current_props)
        compound_obj._parent = None


def reparent_compound_array(parent_obj, prop, compound_array):
    """
    Reparent an array of compound objects to a new parent and clear orphan props.
    
    Parameters
    ----------
    parent_obj : BasePlotlyType
        The parent object
    prop : str
        The property name
    compound_array : tuple[BasePlotlyType]
        The array of compound objects to reparent
    """
    if compound_array is not None:
        for obj in compound_array:
            obj._orphan_props.clear()
            obj._parent = parent_obj


def unparent_compound_array(compound_array, current_props_list):
    """
    Unparent an array of compound objects from their parent and update orphan props.
    
    Parameters
    ----------
    compound_array : tuple[BasePlotlyType]
        The array of compound objects to unparent
    current_props_list : list[dict]
        List of current properties dicts to update orphan props with
    """
    if compound_array is not None:
        for obj, props in zip(compound_array, current_props_list):
            if props is not None:
                obj._orphan_props.update(props)
            obj._parent = None


# =============================================================================
# Compound property setting utilities
# =============================================================================
def _get_current_and_new_props(current_val, new_val, is_array=False):
    """
    Get deep copies of current and new properties for compound objects.
    
    Parameters
    ----------
    current_val : BasePlotlyType|tuple[BasePlotlyType]
        The current value
    new_val : BasePlotlyType|tuple[BasePlotlyType]
        The new value
    is_array : bool
        Whether the value is an array type
        
    Returns
    -------
    tuple
        (current_props, new_props) where each is either a dict or list of dicts
    """
    # Get current props
    if current_val is not None:
        if is_array:
            current_props = [deepcopy(cv._props) for cv in current_val]
        else:
            current_props = deepcopy(current_val._props)
    else:
        current_props = None
    
    # Get new props
    if new_val is not None:
        if is_array:
            new_props = [deepcopy(nv._props) for nv in new_val]
        else:
            new_props = deepcopy(new_val._props)
    else:
        new_props = None
    
    return current_props, new_props


def _update_props_dict(plotly_obj, prop, new_props):
    """
    Update the _props dict for a property.
    
    Parameters
    ----------
    plotly_obj : BasePlotlyType
        The plotly object
    prop : str
        The property name
    new_props : dict|list[dict]
        The new properties
    """
    if not plotly_obj._in_batch_mode:
        if not new_props:
            if plotly_obj._props and prop in plotly_obj._props:
                plotly_obj._props.pop(prop)
        else:
            init_plotly_object(plotly_obj)
            plotly_obj._props[prop] = new_props


def _send_prop_update_if_changed(plotly_obj, prop, current_props, new_props):
    """
    Send property update notification if values changed.
    
    Parameters
    ----------
    plotly_obj : BasePlotlyType
        The plotly object
    prop : str
        The property name
    current_props : dict|list[dict]
        The current properties
    new_props : dict|list[dict]
        The new properties
    """
    from .basedatatypes import BasePlotlyType
    
    if not BasePlotlyType._vals_equal(current_props, new_props):
        plotly_obj._send_prop_set(prop, new_props)


def set_compound_prop(plotly_obj, prop, val):
    """
    Set a compound property value.
    
    Parameters
    ----------
    plotly_obj : BasePlotlyType
        The plotly object
    prop : str
        The property name
    val : BasePlotlyType
        The new compound object value
        
    Returns
    -------
    BasePlotlyType
        The coerced assigned object
    """
    from plotly.basedatatypes import Undefined
    
    # Handle Undefined case
    if val is Undefined:
        return
    
    # Validate and coerce
    validator = plotly_obj._get_validator(prop)
    val = validator.validate_coerce(val, skip_invalid=plotly_obj._skip_invalid)
    
    # Save deep copies of current and new states
    curr_val = plotly_obj._compound_props.get(prop, None)
    curr_dict_val, new_dict_val = _get_current_and_new_props(curr_val, val, is_array=False)
    
    # Update _props dict
    _update_props_dict(plotly_obj, prop, new_dict_val)
    
    # Send update if there was a change
    _send_prop_update_if_changed(plotly_obj, prop, curr_dict_val, new_dict_val)
    
    # Reparent new value
    reparent_compound_object(plotly_obj, prop, val)
    
    # Unparent old value
    unparent_compound_object(curr_val, curr_dict_val)
    
    # Update compound props store
    plotly_obj._compound_props[prop] = val
    return val


def set_compound_array_prop(plotly_obj, prop, val):
    """
    Set a compound array property value.
    
    Parameters
    ----------
    plotly_obj : BasePlotlyType
        The plotly object
    prop : str
        The property name
    val : tuple[BasePlotlyType]
        The new compound array value
        
    Returns
    -------
    tuple[BasePlotlyType]
        The coerced assigned object
    """
    from plotly.basedatatypes import Undefined
    
    # Handle Undefined case
    if val is Undefined:
        return
    
    # Validate and coerce
    validator = plotly_obj._get_validator(prop)
    val = validator.validate_coerce(val, skip_invalid=plotly_obj._skip_invalid)
    
    # Save deep copies of current and new states
    curr_val = plotly_obj._compound_array_props.get(prop, None)
    curr_dict_vals, new_dict_vals = _get_current_and_new_props(curr_val, val, is_array=True)
    
    # Update _props dict
    _update_props_dict(plotly_obj, prop, new_dict_vals)
    
    # Send update if there was a change
    _send_prop_update_if_changed(plotly_obj, prop, curr_dict_vals, new_dict_vals)
    
    # Reparent new values
    reparent_compound_array(plotly_obj, prop, val)
    
    # Unparent old values
    unparent_compound_array(curr_val, curr_dict_vals)
    
    # Update compound array props store
    plotly_obj._compound_array_props[prop] = val
    return val


# =============================================================================
# Batch edit utilities
# =============================================================================
def create_batch_edits():
    """
    Create empty batch edit structures for trace and layout edits.
    
    Returns
    -------
    tuple[OrderedDict, OrderedDict]
        A tuple of (batch_trace_edits, batch_layout_edits)
    """
    return OrderedDict(), OrderedDict()


# =============================================================================
# Validation utilities
# =============================================================================
def validate_data(validator, data, skip_invalid=False, validate=True):
    """
    Validate and coerce trace data.
    
    Parameters
    ----------
    validator : BaseDataValidator
        The data validator
    data : list|tuple
        The data to validate
    skip_invalid : bool
        Whether to skip invalid entries
    validate : bool
        Whether to perform validation
        
    Returns
    -------
    tuple
        Validated and coerced data
    """
    return validator.validate_coerce(
        data, skip_invalid=skip_invalid, _validate=validate
    )


def validate_layout(validator, layout, skip_invalid=False, validate=True):
    """
    Validate and coerce layout.
    
    Parameters
    ----------
    validator : LayoutValidator
        The layout validator
    layout : dict|BaseLayoutType
        The layout to validate
    skip_invalid : bool
        Whether to skip invalid entries
    validate : bool
        Whether to perform validation
        
    Returns
    -------
    BaseLayoutType
        Validated and coerced layout
    """
    return validator.validate_coerce(
        layout, skip_invalid=skip_invalid, _validate=validate
    )


def validate_frames(validator, frames, skip_invalid=False):
    """
    Validate and coerce frames.
    
    Parameters
    ----------
    validator : FramesValidator
        The frames validator
    frames : list|tuple
        The frames to validate
    skip_invalid : bool
        Whether to skip invalid entries
        
    Returns
    -------
    tuple
        Validated and coerced frames
    """
    return validator.validate_coerce(frames, skip_invalid=skip_invalid)


def process_kwargs(figure_obj, kwargs, skip_invalid=False):
    """
    Process keyword arguments for figure initialization.
    
    Parameters
    ----------
    figure_obj : BaseFigure
        The figure object
    kwargs : dict
        Keyword arguments to process
    skip_invalid : bool
        Whether to skip invalid entries
        
    Raises
    ------
    TypeError
        If an invalid property is encountered and skip_invalid is False
    """
    from .basedatatypes import _check_path_in_prop_tree
    
    for k, v in kwargs.items():
        err = _check_path_in_prop_tree(figure_obj, k)
        if err is None:
            figure_obj[k] = v
        elif not skip_invalid:
            type_err = TypeError("invalid Figure property: {}".format(k))
            type_err.args = (
                type_err.args[0]
                + """
%s"""
                % (err.args[0],),
            )
            raise type_err


# =============================================================================
# Update utilities
# =============================================================================
def update_plotly_object(plotly_obj, update_obj, overwrite=False):
    """
    Update a plotly object with new values.
    
    This is a refactored version of BaseFigure._perform_update that handles
    both compound and simple properties with proper validation.
    
    Parameters
    ----------
    plotly_obj : BasePlotlyType|tuple[BasePlotlyType]
        The object to update
    update_obj : dict|list[dict]|tuple[dict]
        The update values
    overwrite : bool
        Whether to overwrite properties without recursion
    """
    from _plotly_utils.basevalidators import (
        CompoundValidator,
        CompoundArrayValidator,
    )
    from .basedatatypes import BasePlotlyType, BaseLayoutType, _check_path_in_prop_tree
    
    if update_obj is None:
        return
    
    if isinstance(plotly_obj, BasePlotlyType):
        _update_single_plotly_obj(
            plotly_obj, update_obj, overwrite,
            CompoundValidator, CompoundArrayValidator,
            BaseLayoutType, _check_path_in_prop_tree
        )
    elif isinstance(plotly_obj, tuple):
        _update_tuple_plotly_obj(plotly_obj, update_obj)
    else:
        raise ValueError(
            "Unexpected plotly object with type {typ}".format(typ=type(plotly_obj))
        )


def _update_single_plotly_obj(
    plotly_obj, update_obj, overwrite,
    CompoundValidator, CompoundArrayValidator,
    BaseLayoutType, _check_path_in_prop_tree
):
    """Internal helper to update a single BasePlotlyType object."""
    # Late import to avoid circular import issues
    from .basedatatypes import BasePlotlyType
    
    # Handle initializing subplot ids for missing keys
    for key in update_obj:
        if key not in plotly_obj and isinstance(plotly_obj, BaseLayoutType):
            match = plotly_obj._subplot_re_match(key)
            if match:
                plotly_obj[key] = {}
                continue
        
        err = _check_path_in_prop_tree(plotly_obj, key, error_cast=ValueError)
        if err is not None:
            raise err
    
    # Convert update_obj to dict if it's a BasePlotlyType
    if isinstance(update_obj, BasePlotlyType):
        update_obj = update_obj.to_plotly_json()
    
    # Process valid properties
    for key, val in update_obj.items():
        if overwrite:
            plotly_obj[key] = val
            continue
        
        validator = plotly_obj._get_prop_validator(key)
        
        if isinstance(validator, CompoundValidator) and isinstance(val, dict):
            # Update compound objects recursively
            update_plotly_object(plotly_obj[key], val)
        elif isinstance(validator, CompoundArrayValidator):
            _update_compound_array(plotly_obj, key, val)
        else:
            # Assign non-compound value
            plotly_obj[key] = val


def _update_compound_array(plotly_obj, key, val):
    """Internal helper to update a compound array property."""
    if plotly_obj[key]:
        # Merge val into existing elements
        update_plotly_object(plotly_obj[key], val)
        
        # Append extra elements if update tuple is longer
        if isinstance(val, (list, tuple)) and len(val) > len(plotly_obj[key]):
            plotly_obj[key] = plotly_obj[key] + tuple(
                val[len(plotly_obj[key]):]
            )
    else:
        # Accept val as is for empty/uninitialized list
        plotly_obj[key] = val


def _update_tuple_plotly_obj(plotly_obj, update_obj):
    """Internal helper to update a tuple of BasePlotlyType objects."""
    if len(update_obj) == 0:
        return
    
    for i, plotly_element in enumerate(plotly_obj):
        if isinstance(update_obj, dict):
            if i in update_obj:
                update_element = update_obj[i]
            else:
                continue
        else:
            update_element = update_obj[i % len(update_obj)]
        update_plotly_object(plotly_element, update_element)
