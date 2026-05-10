"""
serializer.py — Converts a matplotlib Figure into a portable JSON-serializable dict.
Captures: figure layout, all axes, all artists (lines, scatter, bar, images, surfaces),
annotations, legends, colorbars, text objects, and raw data arrays.
"""

import numpy as np
import matplotlib
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.collections import PathCollection, PolyCollection, LineCollection, QuadMesh
from matplotlib.patches import FancyArrowPatch, Rectangle, Ellipse, FancyBboxPatch
from matplotlib.image import AxesImage
from matplotlib.text import Annotation
from matplotlib.legend import Legend
from matplotlib.colorbar import Colorbar
import base64
import io
import warnings


def _color_to_hex(color):
    """Convert any matplotlib color spec to hex string."""
    if color is None:
        return None
    try:
        rgba = matplotlib.colors.to_rgba(color)
        return matplotlib.colors.to_hex(rgba, keep_alpha=True)
    except Exception:
        return str(color)


def _safe_float(v):
    """Convert to float safely, return None if not possible."""
    try:
        f = float(v)
        return None if (np.isnan(f) or np.isinf(f)) else f
    except Exception:
        return None


def _array_to_list(arr):
    """Convert numpy array to nested Python list, handling special values."""
    if arr is None:
        return None
    arr = np.asarray(arr, dtype=float)
    # Replace inf/nan with None for JSON compatibility
    arr_list = arr.tolist()
    def sanitize(v):
        if isinstance(v, float) and (np.isnan(v) or np.isinf(v)):
            return None
        if isinstance(v, list):
            return [sanitize(x) for x in v]
        return v
    return sanitize(arr_list)


def _serialize_font(obj, prefix=''):
    """Extract font properties from a text artist."""
    props = {}
    try:
        props['size'] = _safe_float(obj.get_fontsize())
        props['family'] = obj.get_fontfamily()[0] if obj.get_fontfamily() else 'sans-serif'
        props['weight'] = obj.get_fontweight()
        props['style'] = obj.get_fontstyle()
        props['color'] = _color_to_hex(obj.get_color())
    except Exception:
        pass
    return props


def _is_close(value, target=0.0):
    try:
        return abs(float(value) - target) < 1e-9
    except Exception:
        return False


def _is_full_axes_bbox(bbox):
    if not bbox or len(bbox) < 4:
        return False
    return (
        _is_close(bbox[0], 0)
        and _is_close(bbox[1], 0)
        and _is_close(bbox[2], 1)
        and _is_close(bbox[3], 1)
    )


def _serialize_text(text_obj):
    """Serialize a matplotlib Text object."""
    if text_obj is None:
        return None
    return {
        'text': text_obj.get_text(),
        'x': _safe_float(text_obj.get_position()[0]),
        'y': _safe_float(text_obj.get_position()[1]),
        'visible': text_obj.get_visible(),
        'rotation': _safe_float(text_obj.get_rotation()),
        'ha': text_obj.get_ha(),
        'va': text_obj.get_va(),
        'font': _serialize_font(text_obj),
    }


def _serialize_line(line):
    """Serialize a Line2D artist."""
    xdata = line.get_xdata()
    ydata = line.get_ydata()
    return {
        'type': 'line',
        'label': line.get_label(),
        'visible': line.get_visible(),
        'xdata': _array_to_list(np.asarray(xdata, dtype=float)),
        'ydata': _array_to_list(np.asarray(ydata, dtype=float)),
        'color': _color_to_hex(line.get_color()),
        'linewidth': _safe_float(line.get_linewidth()),
        'linestyle': line.get_linestyle(),
        'drawstyle': line.get_drawstyle(),
        'dash_capstyle': line.get_dash_capstyle(),
        'solid_capstyle': line.get_solid_capstyle(),
        'dash_joinstyle': line.get_dash_joinstyle(),
        'solid_joinstyle': line.get_solid_joinstyle(),
        'marker': line.get_marker(),
        'markersize': _safe_float(line.get_markersize()),
        'markerfacecolor': _color_to_hex(line.get_markerfacecolor()),
        'markeredgecolor': _color_to_hex(line.get_markeredgecolor()),
        'markeredgewidth': _safe_float(line.get_markeredgewidth()),
        'alpha': _safe_float(line.get_alpha()) if line.get_alpha() is not None else 1.0,
        'zorder': line.get_zorder(),
    }


def _line_has_data(line):
    """Return True when a Line2D contains real plotted data."""
    try:
        return len(line.get_xdata()) > 0 and len(line.get_ydata()) > 0
    except Exception:
        return False


def _scatter_has_data(coll):
    """Return True when a PathCollection contains real point offsets."""
    try:
        return len(coll.get_offsets()) > 0
    except Exception:
        return False


def _serialize_scatter(coll):
    """Serialize a PathCollection (scatter plot)."""
    offsets = coll.get_offsets()
    xdata = offsets[:, 0] if len(offsets) > 0 else []
    ydata = offsets[:, 1] if len(offsets) > 0 else []

    sizes = coll.get_sizes()
    facecolors = coll.get_facecolors()
    edgecolors = coll.get_edgecolors()

    fc_list = [_color_to_hex(c) for c in facecolors] if len(facecolors) > 0 else ['#1f77b4']
    ec_list = [_color_to_hex(c) for c in edgecolors] if len(edgecolors) > 0 else ['none']

    return {
        'type': 'scatter',
        'label': coll.get_label(),
        'visible': coll.get_visible(),
        'xdata': _array_to_list(np.asarray(xdata, dtype=float)),
        'ydata': _array_to_list(np.asarray(ydata, dtype=float)),
        'sizes': sizes.tolist() if hasattr(sizes, 'tolist') else list(sizes),
        'facecolors': fc_list,
        'edgecolors': ec_list,
        'alpha': _safe_float(coll.get_alpha()) if coll.get_alpha() is not None else 1.0,
        'zorder': coll.get_zorder(),
        'linewidths': coll.get_linewidths().tolist() if hasattr(coll.get_linewidths(), 'tolist') else [1.0],
        'marker': 'o',
    }


def _serialize_bar(patch_list, label=''):
    """Serialize a list of Rectangle patches (bar chart)."""
    bars = []
    for p in patch_list:
        bars.append({
            'x': _safe_float(p.get_x()),
            'y': _safe_float(p.get_y()),
            'width': _safe_float(p.get_width()),
            'height': _safe_float(p.get_height()),
            'facecolor': _color_to_hex(p.get_facecolor()),
            'edgecolor': _color_to_hex(p.get_edgecolor()),
            'linewidth': _safe_float(p.get_linewidth()),
            'hatch': p.get_hatch(),
            'alpha': _safe_float(p.get_alpha()) if p.get_alpha() is not None else 1.0,
            'zorder': p.get_zorder(),
        })
    return {
        'type': 'bar',
        'label': label,
        'visible': True,
        'bars': bars,
        'zorder': bars[0].get('zorder', 2) if bars else 2,
    }


def _serialize_image(img):
    """Serialize an AxesImage (imshow)."""
    try:
        arr = img.get_array()
        if arr is None:
            return None
        buf = io.BytesIO()
        extent = img.get_extent()  # [xmin, xmax, ymin, ymax]
        # Save image array as PNG base64
        import PIL.Image
        if arr.ndim == 2:
            pil_img = PIL.Image.fromarray(np.uint8(matplotlib.colors.Normalize()(arr) * 255), mode='L')
        elif arr.ndim == 3 and arr.shape[2] == 4:
            pil_img = PIL.Image.fromarray(np.uint8(arr * 255 if arr.max() <= 1.0 else arr), mode='RGBA')
        else:
            pil_img = PIL.Image.fromarray(np.uint8(arr * 255 if arr.max() <= 1.0 else arr), mode='RGB')
        pil_img.save(buf, format='PNG')
        b64 = base64.b64encode(buf.getvalue()).decode('utf-8')
        return {
            'type': 'image',
            'label': img.get_label(),
            'visible': img.get_visible(),
            'data_b64': b64,
            'extent': list(extent) if extent is not None else None,
            'cmap': img.get_cmap().name if img.get_cmap() else 'viridis',
            'alpha': _safe_float(img.get_alpha()) if img.get_alpha() is not None else 1.0,
            'interpolation': img.get_interpolation(),
        }
    except Exception:
        return None


def _serialize_annotation(ann):
    """Serialize an Annotation object."""
    xy = ann.xy if hasattr(ann, 'xy') else (0, 0)
    xytext = ann.xyann if hasattr(ann, 'xyann') else ann.get_position()
    arrow_props = {}
    if ann.arrowprops:
        ap = ann.arrowprops
        arrow_props = {
            'arrowstyle': ap.get('arrowstyle', '->'),
            'color': _color_to_hex(ap.get('color', 'black')),
        }
    return {
        'type': 'annotation',
        'text': ann.get_text(),
        'xy': [_safe_float(xy[0]), _safe_float(xy[1])],
        'xytext': [_safe_float(xytext[0]), _safe_float(xytext[1])],
        'font': _serialize_font(ann),
        'color': _color_to_hex(ann.get_color()),
        'arrowprops': arrow_props,
        'visible': ann.get_visible(),
    }


def _serialize_axes(ax):
    """Full serialization of a single Axes object."""
    result = {}

    # --- Position & geometry ---
    pos = ax.get_position()
    result['position'] = [pos.x0, pos.y0, pos.width, pos.height]
    result['title'] = _serialize_text(ax.title)
    result['xlabel'] = _serialize_text(ax.xaxis.label)
    result['ylabel'] = _serialize_text(ax.yaxis.label)
    if result['xlabel'].get('text') and _is_close(result['xlabel'].get('y'), 0):
        result['xlabel']['y'] = -0.14
    if result['ylabel'].get('text') and _is_close(result['ylabel'].get('x'), 0):
        result['ylabel']['x'] = -0.14

    # --- Axis limits ---
    result['xlim'] = list(ax.get_xlim())
    result['ylim'] = list(ax.get_ylim())
    result['xscale'] = ax.get_xscale()
    result['yscale'] = ax.get_yscale()

    # --- Ticks ---
    result['xticks'] = _array_to_list(ax.get_xticks())
    result['yticks'] = _array_to_list(ax.get_yticks())
    result['xticklabels'] = [t.get_text() for t in ax.get_xticklabels()]
    result['yticklabels'] = [t.get_text() for t in ax.get_yticklabels()]
    result['xtick_direction'] = ax.xaxis.get_tick_params()['direction'] if 'direction' in ax.xaxis.get_tick_params() else 'out'
    result['ytick_direction'] = ax.yaxis.get_tick_params()['direction'] if 'direction' in ax.yaxis.get_tick_params() else 'out'

    tick_labels = ax.get_xticklabels() + ax.get_yticklabels()
    first_tick = next((t for t in tick_labels if t is not None), None)
    result['font'] = {
        'family': first_tick.get_fontfamily()[0] if first_tick and first_tick.get_fontfamily() else 'Times New Roman',
        'size': _safe_float(first_tick.get_fontsize()) if first_tick else 18,
    }

    # --- Grid ---
    result['grid_major_x'] = ax.xaxis._major_tick_kw.get('gridOn', False)
    result['grid_major_y'] = ax.yaxis._major_tick_kw.get('gridOn', False)
    result['grid'] = {
        'major': bool(result['grid_major_x'] or result['grid_major_y']),
        'minor': bool(ax.xaxis._minor_tick_kw.get('gridOn', False) or ax.yaxis._minor_tick_kw.get('gridOn', False)),
        'color': _color_to_hex(ax.xaxis._major_tick_kw.get('grid_color', '#b0b0b0')),
        'alpha': _safe_float(ax.xaxis._major_tick_kw.get('grid_alpha')) or 1.0,
        'linestyle': ax.xaxis._major_tick_kw.get('grid_linestyle', '-'),
        'linewidth': _safe_float(ax.xaxis._major_tick_kw.get('grid_linewidth')) or 0.8,
        'minor_color': _color_to_hex(ax.xaxis._minor_tick_kw.get('grid_color', '#d0d0d0')),
        'minor_alpha': _safe_float(ax.xaxis._minor_tick_kw.get('grid_alpha')) or 0.4,
        'minor_linestyle': ax.xaxis._minor_tick_kw.get('grid_linestyle', ':'),
        'minor_linewidth': _safe_float(ax.xaxis._minor_tick_kw.get('grid_linewidth')) or 0.5,
    }

    # --- Appearance ---
    result['facecolor'] = _color_to_hex(ax.get_facecolor())
    result['edgecolor'] = _color_to_hex(ax.get_facecolor())
    result['visible'] = ax.get_visible()
    result['box_aspect'] = None  # placeholder

    # Spine colors
    result['spines'] = {}
    for spine_name, spine in ax.spines.items():
        result['spines'][spine_name] = {
            'visible': spine.get_visible(),
            'color': _color_to_hex(spine.get_edgecolor()),
            'linewidth': _safe_float(spine.get_linewidth()),
        }

    # --- 3D support (basic) ---
    is_3d = hasattr(ax, 'get_zlim')
    result['is_3d'] = is_3d
    if is_3d:
        result['zlim'] = list(ax.get_zlim())
        result['zlabel'] = _serialize_text(ax.zaxis.label)
        result['elev'] = _safe_float(ax.elev)
        result['azim'] = _safe_float(ax.azim)

    # --- Artists ---
    artists = []
    bar_patches = {}  # group bar patches by label

    # Track which patches belong to bars
    bar_containers = [c for c in ax.containers if hasattr(c, 'patches')]

    for child in ax.get_children():
        label = getattr(child, '_label', '') or ''
        skip = label.startswith('_')  # internal artists

        if isinstance(child, Line2D) and _line_has_data(child):
            artists.append(_serialize_line(child))

        elif isinstance(child, PathCollection) and _scatter_has_data(child):
            artists.append(_serialize_scatter(child))

        elif isinstance(child, AxesImage) and not skip:
            img_data = _serialize_image(child)
            if img_data:
                artists.append(img_data)

        elif isinstance(child, Annotation) and not skip:
            artists.append(_serialize_annotation(child))

        elif child.__class__.__name__ == 'Text' and not skip and child.get_text():
            artists.append({
                'type': 'text',
                'text': child.get_text(),
                'x': _safe_float(child.get_position()[0]),
                'y': _safe_float(child.get_position()[1]),
                'color': _color_to_hex(child.get_color()),
                'rotation': _safe_float(child.get_rotation()),
                'ha': child.get_ha(),
                'va': child.get_va(),
                'font': _serialize_font(child),
                'visible': child.get_visible(),
            })

    # Serialize bar containers properly
    for container in bar_containers:
        if hasattr(container, 'patches') and len(container.patches) > 0:
            lbl = container.get_label() if hasattr(container, 'get_label') else ''
            artists.append(_serialize_bar(container.patches, label=lbl))

    result['artists'] = artists

    # --- Legend ---
    legend = ax.get_legend()
    result['legend'] = None
    if legend is not None:
        loc = legend._loc if hasattr(legend, '_loc') else 0
        bbox = None
        try:
            raw_bbox = legend.get_bbox_to_anchor().transformed(ax.transAxes.inverted())
            bbox = [raw_bbox.x0, raw_bbox.y0, raw_bbox.width, raw_bbox.height]
        except Exception:
            bbox = None
        if loc == 0 and _is_full_axes_bbox(bbox):
            bbox = None
        first_text = legend.get_texts()[0] if legend.get_texts() else None
        ncol = getattr(legend, '_ncols', getattr(legend, '_ncol', 1))
        result['legend'] = {
            'visible': legend.get_visible(),
            'loc': loc,
            'bbox_to_anchor': bbox,
            'mode': 'code',
            'code_loc': loc,
            'code_bbox_to_anchor': bbox,
            'frameon': legend.get_frame_on(),
            'framealpha': _safe_float(legend.get_frame().get_alpha()) if legend.get_frame() else 0.8,
            'fontsize': _safe_float(first_text.get_fontsize()) if first_text else 18,
            'fontfamily': first_text.get_fontfamily()[0] if first_text and first_text.get_fontfamily() else 'Times New Roman',
            'title': legend.get_title().get_text() if legend.get_title() else '',
            'ncol': int(ncol) if ncol else 1,
            'orientation': 'vertical',
            'handletextpad': _safe_float(getattr(legend, 'handletextpad', 0.8)),
        }

    return result


def serialize_figure(fig):
    """
    Convert a matplotlib Figure to a fully serializable Python dict.

    Parameters
    ----------
    fig : matplotlib.figure.Figure

    Returns
    -------
    dict — JSON-serializable representation of the entire figure.
    """
    data = {
        'version': '1.0.0',
        'generator': 'MatPlotEdit',
        'matplotlib_version': matplotlib.__version__,
        'figure': {},
        'axes': [],
    }

    # Figure-level properties
    fig_width, fig_height = fig.get_size_inches()
    data['figure'] = {
        'width_inches': _safe_float(fig_width),
        'height_inches': _safe_float(fig_height),
        'dpi': _safe_float(fig.get_dpi()),
        'facecolor': _color_to_hex(fig.get_facecolor()),
        'edgecolor': _color_to_hex(fig.get_edgecolor()),
        'title': fig._suptitle.get_text() if fig._suptitle else '',
        'fontfamily': fig._suptitle.get_fontfamily()[0] if fig._suptitle and fig._suptitle.get_fontfamily() else 'Times New Roman',
        'fontsize': _safe_float(fig._suptitle.get_fontsize()) if fig._suptitle else 18,
        'title_x': _safe_float(fig._suptitle.get_position()[0]) if fig._suptitle else 0.5,
        'title_y': _safe_float(fig._suptitle.get_position()[1]) if fig._suptitle else 0.98,
        'canvas_padding_inches': 0.75,
        'tight_layout': False,
    }

    # Serialize each axes
    for ax in fig.get_axes():
        try:
            ax_data = _serialize_axes(ax)
            data['axes'].append(ax_data)
        except Exception as e:
            warnings.warn(f"MatPlotEdit: Could not serialize axes: {e}")

    return data


