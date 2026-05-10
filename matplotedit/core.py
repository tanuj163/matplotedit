import json
from pathlib import Path

from .serializer import serialize_figure


def save(fig, filepath, title=None, open_after=False, *, legacy_html=False):
    """
    Save a Matplotlib figure as a .mpe desktop file.

    New .mpe files are JSON schemas that the PyQt desktop app can reopen,
    edit, save, and export. Pass legacy_html=True if you still want the old
    browser/Plotly single-file HTML output.
    """
    filepath = Path(filepath)
    if filepath.suffix not in (".mpe", ".pyfig", ".json", ".html"):
        filepath = filepath.with_suffix(".mpe")

    fig_data = serialize_figure(fig)
    if title:
        fig_data["figure"]["title"] = title

    if legacy_html or filepath.suffix == ".html":
        from .html_builder import build_html

        filepath.write_text(build_html(fig_data), encoding="utf-8")
    else:
        filepath.write_text(json.dumps(fig_data, indent=2), encoding="utf-8")

    print(f"[MatPlotEdit] Saved -> {filepath.resolve()}")

    if open_after:
        open_viewer(filepath)

    return str(filepath.resolve())


def save_html(fig, filepath, title=None, open_after=False):
    """Compatibility helper for the original self-contained HTML viewer."""
    return save(fig, filepath, title=title, open_after=open_after, legacy_html=True)


def load(filepath):
    """
    Load a .mpe file back into a Python dict (the raw figure schema).

    Parameters
    ----------
    filepath : str or Path

    Returns
    -------
    dict — The figure schema as produced by serialize_figure().
            Keys: 'version', 'figure', 'axes'

    Examples
    --------
    >>> import matplotedit
    >>> schema = matplotedit.load("myplot.mpe")
    >>> print(schema['figure']['width_inches'])
    """
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"MatPlotEdit: File not found: {filepath}")

    content = filepath.read_text(encoding="utf-8")
    stripped = content.lstrip()
    if stripped.startswith("{"):
        return json.loads(content)

    markers = [
        ("/* MATPLOTEDIT_DATA_START */", "/* MATPLOTEDIT_DATA_END */"),
        ("/* MatPlotEdit_DATA_START */", "/* MatPlotEdit_DATA_END */"),
        ("/* PYFIG_DATA_START */", "/* PYFIG_DATA_END */"),
    ]
    marker_start = marker_end = None
    i0 = i1 = -1
    for start, end in markers:
        i0 = content.find(start)
        i1 = content.find(end)
        if i0 != -1 and i1 != -1:
            marker_start, marker_end = start, end
            break
    if i0 == -1 or i1 == -1:
        raise ValueError("MatPlotEdit: Not a valid .mpe/.pyfig file.")

    json_str = content[i0 + len(marker_start): i1].strip()
    if json_str.startswith("const FIGURE_DATA ="):
        json_str = json_str[len("const FIGURE_DATA ="):].strip().rstrip(";")

    return json.loads(json_str)


def open_viewer(filepath):
    """
    Open a .mpe file in the PyQt desktop viewer.
    """
    filepath = Path(filepath).resolve()
    if not filepath.exists():
        raise FileNotFoundError(f"MatPlotEdit: File not found: {filepath}")

    from .qt_viewer import run_app

    print(f"[MatPlotEdit] Opening desktop viewer -> {filepath}")
    return run_app(schema=load(filepath), filepath=filepath)


