"""
renderer.py - Draw a MatPlotEdit JSON schema back onto a Matplotlib Figure.

This is shared by the Qt desktop app and by tests/tools that need to turn a
.mpe schema into an editable Matplotlib figure again.
"""

from __future__ import annotations

import base64
import io
from typing import Any

import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator


def _clean(values):
    if values is None:
        return []
    return [v for v in values if v is not None]


def _line_style(style):
    if style in ("solid", "-", "--", ":", "-.", "none", "None", ""):
        return style
    return style or "-"


def _marker(marker):
    if marker in (None, "None", "none", ""):
        return ""
    return marker


def draw_schema(schema: dict[str, Any], figure=None, display_dpi=None):
    """Render a MatPlotEdit schema onto a Matplotlib Figure and return the figure."""
    fig_info = schema.get("figure", {})
    width = fig_info.get("width_inches") or 8
    height = fig_info.get("height_inches") or 6
    dpi = display_dpi or fig_info.get("dpi") or 100
    padding = max(0, float(fig_info.get("canvas_padding_inches") or 0))
    render_width = width + 2 * padding
    render_height = height + 2 * padding

    fig = figure or plt.figure(figsize=(render_width, render_height), dpi=dpi)
    fig.clear()
    fig.set_size_inches(render_width, render_height, forward=True)
    fig.set_dpi(dpi)

    facecolor = fig_info.get("facecolor")
    if facecolor:
        fig.patch.set_facecolor(facecolor)

    title = fig_info.get("title") or ""
    if title:
        fig.suptitle(
            title,
            fontfamily=fig_info.get("fontfamily") or "Times New Roman",
            fontsize=fig_info.get("fontsize") or 18,
            x=fig_info.get("title_x", 0.5),
            y=fig_info.get("title_y", 0.98),
        )

    axes_data = schema.get("axes") or []
    if not axes_data:
        fig.add_subplot(111)
        return fig

    for idx, ax_data in enumerate(axes_data):
        position = ax_data.get("position")
        projection = "3d" if ax_data.get("is_3d") else None
        if position and len(position) == 4:
            position = _pad_position(position, width, height, padding)
            ax = fig.add_axes(position, projection=projection)
        else:
            ax = fig.add_subplot(len(axes_data), 1, idx + 1, projection=projection)

        _apply_axes_properties(ax, ax_data)
        for artist in ax_data.get("artists") or []:
            _draw_artist(ax, artist)

        _apply_fixed_ticks(ax, ax_data)
        _apply_limits(ax, ax_data)

        legend = ax_data.get("legend")
        if legend and legend.get("visible", True):
            loc = _legend_loc(legend.get("loc", "best"))
            if legend.get("mode") == "manual" and loc == "best":
                loc = "upper left"
            handles, labels = ax.get_legend_handles_labels()
            ncol = len(labels) if legend.get("orientation") == "horizontal" and labels else int(legend.get("ncol") or 1)
            kwargs = {
                "loc": loc,
                "frameon": legend.get("frameon", True),
                "fontsize": legend.get("fontsize") or 18,
                "title": legend.get("title") or None,
                "ncol": max(1, ncol),
                "handletextpad": legend.get("handletextpad", 0.8),
                "prop": {
                    "family": legend.get("fontfamily") or (ax_data.get("font") or {}).get("family") or "Times New Roman",
                    "size": legend.get("fontsize") or 18,
                },
            }
            bbox = legend.get("bbox_to_anchor")
            if bbox and len(bbox) >= 2 and loc != "best" and not _is_full_axes_bbox(bbox):
                kwargs["bbox_to_anchor"] = (_clamp_anchor_value(bbox[0]), _clamp_anchor_value(bbox[1]))
            leg = ax.legend(**kwargs)
            if leg:
                leg.set_draggable(True, update="bbox")

    return fig


def _pad_position(position, width, height, padding):
    if padding <= 0:
        return position
    render_width = width + 2 * padding
    render_height = height + 2 * padding
    left, bottom, ax_width, ax_height = position
    return [
        (padding + left * width) / render_width,
        (padding + bottom * height) / render_height,
        (ax_width * width) / render_width,
        (ax_height * height) / render_height,
    ]


def _apply_axes_properties(ax, ax_data):
    title = ax_data.get("title") or {}
    xlabel = ax_data.get("xlabel") or {}
    ylabel = ax_data.get("ylabel") or {}
    axis_font = ax_data.get("font") or {}
    font_family = axis_font.get("family") or "Times New Roman"
    tick_size = axis_font.get("size") or 18

    if title.get("text"):
        ax.set_title(
            title.get("text"),
            fontsize=(title.get("font") or {}).get("size") or tick_size,
            fontfamily=(title.get("font") or {}).get("family") or font_family,
        )
    ax.set_xlabel(
        xlabel.get("text") or "",
        fontsize=(xlabel.get("font") or {}).get("size") or tick_size,
        fontfamily=(xlabel.get("font") or {}).get("family") or font_family,
    )
    ax.set_ylabel(
        ylabel.get("text") or "",
        fontsize=(ylabel.get("font") or {}).get("size") or tick_size,
        fontfamily=(ylabel.get("font") or {}).get("family") or font_family,
    )
    if xlabel.get("text"):
        ax.xaxis.set_label_coords(
            _coord_or_default(xlabel.get("x"), 0.5),
            _coord_or_default(xlabel.get("y"), -0.14),
        )
    if ylabel.get("text"):
        ax.yaxis.set_label_coords(
            _coord_or_default(ylabel.get("x"), -0.14),
            _coord_or_default(ylabel.get("y"), 0.5),
        )

    if tick_size or font_family:
        ax.tick_params(labelsize=tick_size or None)
        for label in ax.get_xticklabels() + ax.get_yticklabels():
            if font_family:
                label.set_fontfamily(font_family)

    _apply_limits(ax, ax_data)
    if ax_data.get("xticks"):
        ax.xaxis.set_major_locator(FixedLocator(_clean(ax_data["xticks"])))
    if ax_data.get("yticks"):
        ax.yaxis.set_major_locator(FixedLocator(_clean(ax_data["yticks"])))
    if ax_data.get("xscale"):
        ax.set_xscale(ax_data["xscale"])
    if ax_data.get("yscale"):
        ax.set_yscale(ax_data["yscale"])

    if ax_data.get("is_3d"):
        if ax_data.get("zlim"):
            ax.set_zlim(ax_data["zlim"])
        zlabel = ax_data.get("zlabel") or {}
        ax.set_zlabel(zlabel.get("text") or "")
        if ax_data.get("elev") is not None and ax_data.get("azim") is not None:
            ax.view_init(elev=ax_data["elev"], azim=ax_data["azim"])

    facecolor = ax_data.get("facecolor")
    if facecolor:
        ax.set_facecolor(facecolor)

    grid = ax_data.get("grid") or {}
    major_on = bool(grid.get("major", ax_data.get("grid_major_x") or ax_data.get("grid_major_y")))
    minor_on = bool(grid.get("minor", False))
    if minor_on:
        ax.minorticks_on()
    if major_on and grid.get("linestyle") != "none":
        ax.grid(
            True,
            which="major",
            color=grid.get("color") or "#b0b0b0",
            alpha=grid.get("alpha", 1.0),
            linestyle=grid.get("linestyle") or "-",
            linewidth=grid.get("linewidth", 0.8),
        )
    else:
        ax.grid(False, which="major")
    if minor_on and grid.get("minor_linestyle") != "none":
        ax.grid(
            True,
            which="minor",
            color=grid.get("minor_color") or "#d0d0d0",
            alpha=grid.get("minor_alpha", 0.4),
            linestyle=grid.get("minor_linestyle") or ":",
            linewidth=grid.get("minor_linewidth", 0.5),
        )
    else:
        ax.grid(False, which="minor")

    for name, spine_data in (ax_data.get("spines") or {}).items():
        if name in ax.spines:
            spine = ax.spines[name]
            spine.set_visible(spine_data.get("visible", True))
            if spine_data.get("color"):
                spine.set_color(spine_data["color"])
            if spine_data.get("linewidth") is not None:
                spine.set_linewidth(spine_data["linewidth"])


def _apply_limits(ax, ax_data):
    if ax_data.get("xlim") and len(ax_data["xlim"]) >= 2:
        ax.set_xlim(ax_data["xlim"][0], ax_data["xlim"][1], auto=False)
    if ax_data.get("ylim") and len(ax_data["ylim"]) >= 2:
        ax.set_ylim(ax_data["ylim"][0], ax_data["ylim"][1], auto=False)


def _draw_artist(ax, artist):
    kind = artist.get("type")
    if artist.get("visible", True) is False:
        return

    if kind == "line":
        ax.plot(
            _clean(artist.get("xdata")),
            _clean(artist.get("ydata")),
            label=_public_label(artist),
            color=artist.get("color") or None,
            linewidth=artist.get("linewidth") or 1.5,
            linestyle=_line_style(artist.get("linestyle")),
            drawstyle=artist.get("drawstyle") or "default",
            marker=_marker(artist.get("marker")),
            markersize=artist.get("markersize") or 6,
            markerfacecolor=artist.get("markerfacecolor") or artist.get("color") or None,
            markeredgecolor=artist.get("markeredgecolor") or artist.get("color") or None,
            markeredgewidth=artist.get("markeredgewidth") or 1,
            solid_capstyle=artist.get("solid_capstyle") or "butt",
            dash_capstyle=artist.get("dash_capstyle") or artist.get("solid_capstyle") or "butt",
            solid_joinstyle=artist.get("solid_joinstyle") or "miter",
            dash_joinstyle=artist.get("dash_joinstyle") or artist.get("solid_joinstyle") or "miter",
            alpha=artist.get("alpha", 1.0),
            zorder=_artist_zorder(artist, 2),
        )
    elif kind == "scatter":
        ax.scatter(
            _clean(artist.get("xdata")),
            _clean(artist.get("ydata")),
            s=artist.get("sizes") or 36,
            label=_public_label(artist),
            c=(artist.get("facecolors") or [None]),
            edgecolors=(artist.get("edgecolors") or "none"),
            marker=artist.get("marker") or "o",
            alpha=artist.get("alpha", 1.0),
            linewidths=artist.get("linewidths") or None,
            zorder=_artist_zorder(artist, 2),
        )
    elif kind == "bar":
        bars = artist.get("bars") or []
        ax.bar(
            [b.get("x", 0) for b in bars],
            [b.get("height", 0) for b in bars],
            width=[b.get("width", 0.8) for b in bars],
            bottom=[b.get("y", 0) for b in bars],
            color=[b.get("facecolor") for b in bars],
            edgecolor=[b.get("edgecolor") for b in bars],
            linewidth=[b.get("linewidth") or 1 for b in bars],
            hatch=artist.get("hatch") or (bars[0].get("hatch") if bars else None) or None,
            alpha=artist.get("alpha", 1.0),
            align="edge",
            label=_public_label(artist),
            zorder=_artist_zorder(artist, bars[0].get("zorder", 2) if bars else 2),
        )
    elif kind == "image":
        _draw_image(ax, artist)
    elif kind == "annotation":
        font = artist.get("font") or {}
        arrowprops = dict(artist.get("arrowprops") or {})
        endpoint = arrowprops.pop("endpoint", "")
        head = arrowprops.pop("head", None)
        tail = arrowprops.pop("tail", None)
        endpoint_size = arrowprops.pop("endpoint_size", 7)
        head_size = arrowprops.pop("head_size", endpoint_size)
        tail_size = arrowprops.pop("tail_size", endpoint_size)
        mutation_scale = arrowprops.pop("mutation_scale", max(float(head_size or 7), float(tail_size or 7)) * 2)
        line_width = arrowprops.get("linewidth", 1.5)
        line_style = arrowprops.get("linestyle", "-")
        color = artist.get("color") or arrowprops.get("color") or "#000000"
        if endpoint == "dot head":
            head = head or "dot"
        elif endpoint == "dot tail":
            tail = tail or "dot"
        arrowprops["color"] = arrowprops.get("color") or color
        arrowprops["linewidth"] = line_width
        arrowprops["linestyle"] = line_style
        arrowprops["mutation_scale"] = mutation_scale
        if line_style == "none":
            arrowprops = None
        annotation = ax.annotate(
            artist.get("text") or "",
            xy=artist.get("xy") or (0, 0),
            xytext=artist.get("xytext") or None,
            color=color,
            arrowprops=arrowprops or None,
            fontsize=font.get("size") or 18,
            fontfamily=font.get("family") or "Times New Roman",
            visible=artist.get("visible", True),
            zorder=artist.get("zorder", 3),
        )
        if artist.get("id"):
            annotation.set_gid(artist["id"])
            annotation.set_picker(True)
        if artist.get("visible", True):
            _draw_annotation_endpoint(ax, artist.get("xy"), head, head_size, color, artist.get("zorder", 3))
            _draw_annotation_endpoint(ax, artist.get("xytext"), tail, tail_size, color, artist.get("zorder", 3))
    elif kind == "text":
        font = artist.get("font") or {}
        text = ax.text(
            artist.get("x", 0),
            artist.get("y", 0),
            artist.get("text") or "",
            color=artist.get("color") or font.get("color") or "black",
            fontsize=font.get("size") or 18,
            fontfamily=font.get("family") or "Times New Roman",
            fontweight=font.get("weight") or "normal",
            fontstyle=font.get("style") or "normal",
            rotation=artist.get("rotation") or 0,
            ha=artist.get("ha") or "left",
            va=artist.get("va") or "baseline",
            visible=artist.get("visible", True),
            zorder=artist.get("zorder", 3),
        )
        if artist.get("id"):
            text.set_gid(artist["id"])
            text.set_picker(True)


def _draw_image(ax, artist):
    data_b64 = artist.get("data_b64")
    if not data_b64:
        return
    try:
        from PIL import Image
    except Exception:
        return

    raw = base64.b64decode(data_b64)
    img = Image.open(io.BytesIO(raw))
    ax.imshow(
        img,
        extent=artist.get("extent"),
        alpha=artist.get("alpha", 1.0),
        interpolation=artist.get("interpolation") or "nearest",
    )


def _draw_annotation_endpoint(ax, point, style, size, color, zorder):
    if not point or style in (None, "none", "arrow", "triangle arrow", "filled triangle", "simple arrow", "fancy arrow", "wedge"):
        return
    marker_map = {
        "dot": "o",
        "circle": "o",
        "square": "s",
        "bar": "|",
    }
    marker = marker_map.get(style)
    if not marker:
        return
    facecolor = color if style in ("dot", "square", "bar") else "none"
    ax.plot(
        [point[0]],
        [point[1]],
        linestyle="None",
        marker=marker,
        markersize=size,
        markerfacecolor=facecolor,
        markeredgecolor=color,
        markeredgewidth=1.5,
        zorder=zorder + 0.1,
    )


def _artist_zorder(artist, default):
    if artist.get("layer_order") is not None:
        return int(artist.get("layer_order")) + 2
    return artist.get("zorder", default)


def _public_label(artist):
    label = artist.get("label") or ""
    return None if label.startswith("_") else label


def _legend_loc(loc):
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


def _clamp_anchor_value(value):
    try:
        return min(max(float(value), -0.25), 1.25)
    except Exception:
        return 1.0


def _coord_or_default(value, default):
    try:
        return float(value) if value is not None else default
    except Exception:
        return default


def _safe_xlabel_y(ax, requested):
    bottom = ax.get_position().y0
    height = ax.get_position().height
    if height <= 0:
        return requested
    lowest_visible = (0.055 - bottom) / height
    return max(requested, lowest_visible)


def _safe_ylabel_x(ax, requested):
    left = ax.get_position().x0
    width = ax.get_position().width
    if width <= 0:
        return requested
    leftmost_visible = (0.055 - left) / width
    return max(requested, leftmost_visible)


def _is_full_axes_bbox(bbox):
    if not bbox or len(bbox) < 4:
        return False
    try:
        return (
            abs(float(bbox[0])) < 1e-9
            and abs(float(bbox[1])) < 1e-9
            and abs(float(bbox[2]) - 1) < 1e-9
            and abs(float(bbox[3]) - 1) < 1e-9
        )
    except Exception:
        return False


def _apply_fixed_ticks(ax, ax_data):
    if ax_data.get("xticks"):
        ticks = _clean(ax_data["xticks"])
        ax.xaxis.set_major_locator(FixedLocator(ticks))
        ax.set_xticks(ticks)
    if ax_data.get("yticks"):
        ticks = _clean(ax_data["yticks"])
        ax.yaxis.set_major_locator(FixedLocator(ticks))
        ax.set_yticks(ticks)


