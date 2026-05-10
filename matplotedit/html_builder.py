"""
html_builder.py — Generates a fully self-contained HTML file that acts as
the MatPlotEdit viewer. No Python, no server needed — just open in any browser.

Features:
  - Renders all plot types via Plotly.js
  - Full property editor (axes limits, labels, colors, line styles)
  - Export: PNG, SVG, PDF, JPEG, WebP
  - Pan, Zoom, Hover, Reset
  - Dark/Light theme toggle
  - Save edits back to .mpe file
"""

import json


def build_html(fig_data: dict) -> str:
    """Build a complete self-contained HTML viewer for the given figure schema."""
    json_str = json.dumps(fig_data, indent=None, separators=(',', ':'))

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{fig_data['figure'].get('title', 'MatPlotEdit Viewer') or 'MatPlotEdit Viewer'}</title>
<script src="https://cdn.plot.ly/plotly-2.32.0.min.js"></script>
<style>
/* ───────────────────────────────────────────────
   MatPlotEdit VIEWER — Complete Stylesheet
─────────────────────────────────────────────── */
:root {{
  --bg: #1a1a2e;
  --bg2: #16213e;
  --bg3: #0f3460;
  --panel: #1e2a45;
  --panel2: #253555;
  --border: #2d4a7a;
  --accent: #e94560;
  --accent2: #0f8fff;
  --text: #e8eaf6;
  --text2: #9ab0d0;
  --text3: #5a7a9a;
  --input-bg: #0d1b2e;
  --success: #00e676;
  --warning: #ffd740;
  --shadow: 0 4px 24px rgba(0,0,0,0.5);
  --radius: 8px;
  --font: 'Segoe UI', system-ui, sans-serif;
  --mono: 'Cascadia Code', 'Fira Code', 'Consolas', monospace;
}}
[data-theme="light"] {{
  --bg: #f0f4f8;
  --bg2: #e2e8f0;
  --bg3: #cbd5e0;
  --panel: #ffffff;
  --panel2: #f7fafc;
  --border: #cbd5e0;
  --accent: #e53e3e;
  --accent2: #3182ce;
  --text: #1a202c;
  --text2: #4a5568;
  --text3: #718096;
  --input-bg: #edf2f7;
  --success: #38a169;
  --warning: #d69e2e;
  --shadow: 0 4px 24px rgba(0,0,0,0.12);
}}
*, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: 100%; height: 100%;
  background: var(--bg);
  color: var(--text);
  font-family: var(--font);
  font-size: 13px;
  overflow: hidden;
}}

/* ── App Shell ── */
#app {{
  display: grid;
  grid-template-rows: 48px 1fr;
  grid-template-columns: 1fr 320px;
  height: 100vh;
  width: 100vw;
}}

/* ── Toolbar ── */
#toolbar {{
  grid-column: 1 / -1;
  background: var(--bg2);
  border-bottom: 1px solid var(--border);
  display: flex;
  align-items: center;
  padding: 0 12px;
  gap: 4px;
  box-shadow: var(--shadow);
  z-index: 100;
}}
.toolbar-brand {{
  font-size: 15px;
  font-weight: 700;
  color: var(--accent);
  letter-spacing: 0.05em;
  margin-right: 16px;
  white-space: nowrap;
}}
.toolbar-brand span {{ color: var(--accent2); }}
.tb-sep {{
  width: 1px; height: 28px;
  background: var(--border);
  margin: 0 8px;
}}
.tb-btn {{
  display: flex; align-items: center; gap: 5px;
  padding: 5px 10px;
  border: none;
  border-radius: var(--radius);
  background: transparent;
  color: var(--text2);
  cursor: pointer;
  font-size: 12px;
  font-family: var(--font);
  transition: all 0.15s;
  white-space: nowrap;
}}
.tb-btn:hover {{ background: var(--panel2); color: var(--text); }}
.tb-btn.active {{ background: var(--accent); color: #fff; }}
.tb-btn svg {{ width: 15px; height: 15px; flex-shrink: 0; }}
.tb-spacer {{ flex: 1; }}

/* Export dropdown */
.export-wrap {{ position: relative; }}
.export-menu {{
  display: none;
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 6px 0;
  min-width: 160px;
  box-shadow: var(--shadow);
  z-index: 200;
}}
.export-menu.open {{ display: block; }}
.export-item {{
  padding: 8px 16px;
  cursor: pointer;
  color: var(--text2);
  display: flex; align-items: center; gap: 8px;
  transition: background 0.1s;
}}
.export-item:hover {{ background: var(--panel2); color: var(--text); }}
.export-badge {{
  font-size: 10px;
  padding: 1px 5px;
  border-radius: 3px;
  background: var(--accent2);
  color: #fff;
  margin-left: auto;
}}

/* ── Canvas area ── */
#canvas-area {{
  overflow: hidden;
  position: relative;
  background: var(--bg);
  display: flex;
  align-items: center;
  justify-content: center;
}}
#plot-container {{
  width: 100%;
  height: 100%;
}}

/* ── Side Panel ── */
#side-panel {{
  background: var(--panel);
  border-left: 1px solid var(--border);
  overflow-y: auto;
  display: flex;
  flex-direction: column;
}}
#side-panel::-webkit-scrollbar {{ width: 4px; }}
#side-panel::-webkit-scrollbar-track {{ background: transparent; }}
#side-panel::-webkit-scrollbar-thumb {{ background: var(--border); border-radius: 2px; }}

.panel-section {{
  border-bottom: 1px solid var(--border);
}}
.panel-header {{
  padding: 10px 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
  user-select: none;
  font-weight: 600;
  font-size: 11px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--text3);
  transition: background 0.1s;
}}
.panel-header:hover {{ background: var(--panel2); }}
.panel-header .chevron {{
  transition: transform 0.2s;
  font-size: 10px;
}}
.panel-header.open .chevron {{ transform: rotate(90deg); }}
.panel-body {{
  padding: 10px 14px;
  display: none;
}}
.panel-body.open {{ display: block; }}

/* Form controls */
.field-row {{
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 10px;
}}
.field-row label {{
  font-size: 11px;
  color: var(--text3);
  font-weight: 500;
}}
.field-row input[type="text"],
.field-row input[type="number"],
.field-row select {{
  background: var(--input-bg);
  border: 1px solid var(--border);
  border-radius: 5px;
  color: var(--text);
  padding: 5px 8px;
  font-size: 12px;
  font-family: var(--font);
  width: 100%;
  outline: none;
  transition: border-color 0.15s;
}}
.field-row input:focus,
.field-row select:focus {{
  border-color: var(--accent2);
}}
.field-row input[type="color"] {{
  width: 40px; height: 28px;
  border: 1px solid var(--border);
  border-radius: 5px;
  background: none;
  cursor: pointer;
  padding: 1px;
}}
.field-row-inline {{
  display: flex;
  gap: 8px;
  align-items: center;
  margin-bottom: 10px;
}}
.field-row-inline label {{
  font-size: 11px;
  color: var(--text3);
  flex: 1;
}}
.field-row-inline input[type="checkbox"] {{
  width: 15px; height: 15px; accent-color: var(--accent2);
}}
.double-input {{
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px;
}}

/* Artist list */
.artist-list {{ display: flex; flex-direction: column; gap: 4px; }}
.artist-item {{
  background: var(--panel2);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 7px 10px;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 8px;
  transition: border-color 0.15s;
  position: relative;
}}
.artist-item:hover {{ border-color: var(--accent2); }}
.artist-item.selected {{ border-color: var(--accent); }}
.artist-color-dot {{
  width: 10px; height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
  border: 1px solid rgba(255,255,255,0.2);
}}
.artist-label {{
  font-size: 12px;
  color: var(--text);
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}}
.artist-type {{
  font-size: 10px;
  color: var(--text3);
  font-family: var(--mono);
}}

/* Axes selector */
.axes-tabs {{
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}}
.axes-tab {{
  padding: 4px 10px;
  border-radius: 4px;
  cursor: pointer;
  font-size: 11px;
  background: var(--panel2);
  color: var(--text2);
  border: 1px solid var(--border);
  transition: all 0.15s;
}}
.axes-tab.active {{ background: var(--accent2); color: #fff; border-color: var(--accent2); }}

/* Apply button */
.apply-btn {{
  width: 100%;
  padding: 8px;
  background: var(--accent2);
  color: #fff;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  font-size: 12px;
  font-family: var(--font);
  font-weight: 600;
  margin-top: 6px;
  transition: opacity 0.15s;
}}
.apply-btn:hover {{ opacity: 0.85; }}
.apply-btn.red {{ background: var(--accent); }}

/* Toast */
#toast {{
  position: fixed;
  bottom: 20px;
  left: 50%;
  transform: translateX(-50%) translateY(20px);
  background: var(--success);
  color: #000;
  padding: 8px 20px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 600;
  opacity: 0;
  transition: all 0.3s;
  z-index: 9999;
  pointer-events: none;
}}
#toast.show {{
  opacity: 1;
  transform: translateX(-50%) translateY(0);
}}

/* Axes editor sub-tabs */
.sub-tabs {{
  display: flex;
  gap: 2px;
  margin-bottom: 10px;
  background: var(--input-bg);
  border-radius: 6px;
  padding: 2px;
}}
.sub-tab {{
  flex: 1;
  text-align: center;
  padding: 5px 4px;
  border-radius: 5px;
  cursor: pointer;
  font-size: 11px;
  color: var(--text3);
  transition: all 0.15s;
}}
.sub-tab.active {{ background: var(--panel2); color: var(--text); }}
.sub-tab-content {{ display: none; }}
.sub-tab-content.active {{ display: block; }}

/* Info bar */
#info-bar {{
  position: absolute;
  bottom: 8px;
  left: 8px;
  background: rgba(0,0,0,0.6);
  color: var(--text2);
  font-size: 11px;
  padding: 3px 10px;
  border-radius: 4px;
  pointer-events: none;
  font-family: var(--mono);
}}

/* Save indicator */
.unsaved-dot {{
  width: 7px; height: 7px;
  border-radius: 50%;
  background: var(--warning);
  display: none;
}}
.unsaved-dot.visible {{ display: inline-block; }}
</style>
</head>
<body data-theme="dark">

<div id="app">
  <!-- ── Toolbar ── -->
  <div id="toolbar">
    <div class="toolbar-brand">py<span>fig</span></div>

    <button class="tb-btn" id="btn-home" title="Reset view" onclick="resetView()">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"/>
      </svg>
      Reset View
    </button>

    <div class="tb-sep"></div>

    <!-- Export dropdown -->
    <div class="export-wrap">
      <button class="tb-btn" onclick="toggleExportMenu()" id="export-btn">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/>
        </svg>
        Export ▾
      </button>
      <div class="export-menu" id="export-menu">
        <div class="export-item" onclick="exportFig('png')">🖼️ PNG <span class="export-badge">raster</span></div>
        <div class="export-item" onclick="exportFig('svg')">🎨 SVG <span class="export-badge">vector</span></div>
        <div class="export-item" onclick="exportFig('jpeg')">📷 JPEG</div>
        <div class="export-item" onclick="exportFig('webp')">⚡ WebP</div>
        <div class="export-item" onclick="exportFig('pdf')">📄 PDF</div>
        <div class="export-item" onclick="saveMatPlotEdit()">💾 Save .mpe</div>
      </div>
    </div>

    <div class="tb-sep"></div>

    <button class="tb-btn" id="btn-theme" onclick="toggleTheme()" title="Toggle light/dark">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <circle cx="12" cy="12" r="5"/><path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/>
      </svg>
      Theme
    </button>

    <div class="tb-spacer"></div>

    <span class="unsaved-dot" id="unsaved-dot"></span>
    <button class="tb-btn" onclick="saveMatPlotEdit()" title="Save edits to .mpe">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M19 21H5a2 2 0 01-2-2V5a2 2 0 012-2h11l5 5v11a2 2 0 01-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/><polyline points="7 3 7 8 15 8"/>
      </svg>
      Save
    </button>
  </div>

  <!-- ── Canvas ── -->
  <div id="canvas-area">
    <div id="plot-container"></div>
    <div id="info-bar">Ready</div>
  </div>

  <!-- ── Side Panel ── -->
  <div id="side-panel">

    <!-- Figure Properties -->
    <div class="panel-section">
      <div class="panel-header open" onclick="toggleSection(this)">
        <span>📊 Figure</span><span class="chevron">▶</span>
      </div>
      <div class="panel-body open" id="fig-section">
        <div class="field-row">
          <label>Suptitle</label>
          <input type="text" id="fig-title" placeholder="Figure title..." oninput="markUnsaved()">
        </div>
        <div class="field-row-inline">
          <label>Background Color</label>
          <input type="color" id="fig-bgcolor" onchange="applyFigBg(); markUnsaved()">
        </div>
        <button class="apply-btn" onclick="applyFigureProps()">Apply</button>
      </div>
    </div>

    <!-- Axes Properties -->
    <div class="panel-section">
      <div class="panel-header open" onclick="toggleSection(this)">
        <span>📐 Axes</span><span class="chevron">▶</span>
      </div>
      <div class="panel-body open" id="axes-section">
        <div class="axes-tabs" id="axes-tabs"></div>

        <div class="sub-tabs">
          <div class="sub-tab active" onclick="switchSubTab(this, 'limits')">Limits</div>
          <div class="sub-tab" onclick="switchSubTab(this, 'labels')">Labels</div>
          <div class="sub-tab" onclick="switchSubTab(this, 'grid')">Grid</div>
          <div class="sub-tab" onclick="switchSubTab(this, 'style')">Style</div>
        </div>

        <!-- Limits sub-tab -->
        <div class="sub-tab-content active" id="tab-limits">
          <div class="field-row">
            <label>X Axis Range</label>
            <div class="double-input">
              <input type="number" id="ax-xmin" placeholder="x min" step="any" oninput="markUnsaved()">
              <input type="number" id="ax-xmax" placeholder="x max" step="any" oninput="markUnsaved()">
            </div>
          </div>
          <div class="field-row">
            <label>Y Axis Range</label>
            <div class="double-input">
              <input type="number" id="ax-ymin" placeholder="y min" step="any" oninput="markUnsaved()">
              <input type="number" id="ax-ymax" placeholder="y max" step="any" oninput="markUnsaved()">
            </div>
          </div>
          <div class="field-row">
            <label>X Scale</label>
            <select id="ax-xscale" oninput="markUnsaved()">
              <option value="linear">Linear</option>
              <option value="log">Logarithmic</option>
            </select>
          </div>
          <div class="field-row">
            <label>Y Scale</label>
            <select id="ax-yscale" oninput="markUnsaved()">
              <option value="linear">Linear</option>
              <option value="log">Logarithmic</option>
            </select>
          </div>
          <button class="apply-btn" onclick="applyAxesLimits()">Apply Limits</button>
        </div>

        <!-- Labels sub-tab -->
        <div class="sub-tab-content" id="tab-labels">
          <div class="field-row">
            <label>Title</label>
            <input type="text" id="ax-title" placeholder="Axes title" oninput="markUnsaved()">
          </div>
          <div class="field-row">
            <label>X Label</label>
            <input type="text" id="ax-xlabel" placeholder="X axis label" oninput="markUnsaved()">
          </div>
          <div class="field-row">
            <label>Y Label</label>
            <input type="text" id="ax-ylabel" placeholder="Y axis label" oninput="markUnsaved()">
          </div>
          <div class="field-row">
            <label>Title Font Size</label>
            <input type="number" id="ax-title-size" value="14" min="6" max="48" oninput="markUnsaved()">
          </div>
          <div class="field-row">
            <label>Label Font Size</label>
            <input type="number" id="ax-label-size" value="12" min="6" max="48" oninput="markUnsaved()">
          </div>
          <button class="apply-btn" onclick="applyAxesLabels()">Apply Labels</button>
        </div>

        <!-- Grid sub-tab -->
        <div class="sub-tab-content" id="tab-grid">
          <div class="field-row-inline">
            <label>Show X Grid</label>
            <input type="checkbox" id="ax-xgrid" checked onchange="applyGrid(); markUnsaved()">
          </div>
          <div class="field-row-inline">
            <label>Show Y Grid</label>
            <input type="checkbox" id="ax-ygrid" checked onchange="applyGrid(); markUnsaved()">
          </div>
          <div class="field-row">
            <label>Grid Style</label>
            <select id="ax-grid-style" onchange="applyGrid(); markUnsaved()">
              <option value="dot">Dotted</option>
              <option value="dash">Dashed</option>
              <option value="solid">Solid</option>
              <option value="dashdot">Dash-Dot</option>
            </select>
          </div>
          <div class="field-row">
            <label>Grid Opacity</label>
            <input type="number" id="ax-grid-alpha" value="0.3" min="0" max="1" step="0.05" onchange="applyGrid(); markUnsaved()">
          </div>
          <div class="field-row">
            <label>Grid Color</label>
            <input type="color" id="ax-grid-color" value="#888888" onchange="applyGrid(); markUnsaved()">
          </div>
        </div>

        <!-- Style sub-tab -->
        <div class="sub-tab-content" id="tab-style">
          <div class="field-row-inline">
            <label>Show Legend</label>
            <input type="checkbox" id="ax-legend" checked onchange="applyStyle(); markUnsaved()">
          </div>
          <div class="field-row">
            <label>Legend Position</label>
            <select id="ax-legend-pos" onchange="applyStyle(); markUnsaved()">
              <option value="topleft">Top Left</option>
              <option value="topright">Top Right</option>
              <option value="bottomleft">Bottom Left</option>
              <option value="bottomright">Bottom Right</option>
              <option value="top">Top Center</option>
              <option value="bottom">Bottom Center</option>
            </select>
          </div>
          <div class="field-row-inline">
            <label>Plot Background Color</label>
            <input type="color" id="ax-plotbg" value="#ffffff" onchange="applyStyle(); markUnsaved()">
          </div>
          <div class="field-row-inline">
            <label>Paper Background Color</label>
            <input type="color" id="ax-paperbg" value="#ffffff" onchange="applyStyle(); markUnsaved()">
          </div>
          <div class="field-row">
            <label>Tick Font Size</label>
            <input type="number" id="ax-tick-size" value="11" min="6" max="28" onchange="applyStyle(); markUnsaved()">
          </div>
        </div>
      </div>
    </div>

    <!-- Artists / Traces -->
    <div class="panel-section">
      <div class="panel-header open" onclick="toggleSection(this)">
        <span>🎨 Traces</span><span class="chevron">▶</span>
      </div>
      <div class="panel-body open" id="traces-section">
        <div class="artist-list" id="artist-list"></div>
        <div id="artist-editor" style="margin-top:12px; display:none;">
          <div style="font-size:11px;color:var(--text3);margin-bottom:8px;font-weight:600;" id="artist-editor-title">Edit Trace</div>
          <div class="field-row">
            <label>Label / Name</label>
            <input type="text" id="ae-label" oninput="markUnsaved()">
          </div>
          <div id="ae-line-props">
            <div class="field-row-inline">
              <label>Color</label>
              <input type="color" id="ae-color" onchange="applyArtistProps(); markUnsaved()">
            </div>
            <div class="field-row">
              <label>Line Width</label>
              <input type="number" id="ae-lw" value="2" min="0.5" max="20" step="0.5" onchange="applyArtistProps(); markUnsaved()">
            </div>
            <div class="field-row">
              <label>Line Style</label>
              <select id="ae-ls" onchange="applyArtistProps(); markUnsaved()">
                <option value="solid">Solid</option>
                <option value="dash">Dashed</option>
                <option value="dot">Dotted</option>
                <option value="dashdot">Dash-Dot</option>
              </select>
            </div>
            <div class="field-row">
              <label>Marker</label>
              <select id="ae-marker" onchange="applyArtistProps(); markUnsaved()">
                <option value="">None</option>
                <option value="circle">Circle</option>
                <option value="square">Square</option>
                <option value="diamond">Diamond</option>
                <option value="triangle-up">Triangle Up</option>
                <option value="triangle-down">Triangle Down</option>
                <option value="cross">Cross</option>
                <option value="x">X</option>
                <option value="star">Star</option>
              </select>
            </div>
            <div class="field-row">
              <label>Marker Size</label>
              <input type="number" id="ae-ms" value="6" min="1" max="30" onchange="applyArtistProps(); markUnsaved()">
            </div>
          </div>
          <div class="field-row">
            <label>Opacity</label>
            <input type="number" id="ae-alpha" value="1.0" min="0" max="1" step="0.05" onchange="applyArtistProps(); markUnsaved()">
          </div>
          <div class="field-row-inline">
            <label>Visible</label>
            <input type="checkbox" id="ae-visible" checked onchange="applyArtistProps(); markUnsaved()">
          </div>
          <button class="apply-btn" onclick="applyArtistProps()">Apply</button>
          <button class="apply-btn red" onclick="closeArtistEditor()" style="margin-top:4px;">Done</button>
        </div>
      </div>
    </div>

    <!-- Annotations -->
    <div class="panel-section">
      <div class="panel-header" onclick="toggleSection(this)">
        <span>📝 Annotations</span><span class="chevron">▶</span>
      </div>
      <div class="panel-body" id="ann-section">
        <div class="field-row">
          <label>Add Text Annotation</label>
          <input type="text" id="ann-text" placeholder="Annotation text...">
        </div>
        <div class="double-input" style="margin-bottom:10px;">
          <input type="number" id="ann-x" placeholder="X position" step="any">
          <input type="number" id="ann-y" placeholder="Y position" step="any">
        </div>
        <div class="field-row-inline">
          <label>Color</label>
          <input type="color" id="ann-color" value="#ffffff">
        </div>
        <div class="field-row">
          <label>Font Size</label>
          <input type="number" id="ann-size" value="12" min="6" max="36">
        </div>
        <button class="apply-btn" onclick="addAnnotation()">Add Annotation</button>
        <div id="ann-list" style="margin-top:10px;display:flex;flex-direction:column;gap:4px;"></div>
      </div>
    </div>

    <!-- Data Inspector -->
    <div class="panel-section">
      <div class="panel-header" onclick="toggleSection(this)">
        <span>🔍 Data</span><span class="chevron">▶</span>
      </div>
      <div class="panel-body" id="data-section">
        <div style="font-size:11px;color:var(--text3);margin-bottom:8px;">Hover over plot to inspect data values.</div>
        <div id="data-readout" style="font-family:var(--mono);font-size:11px;color:var(--accent2);min-height:40px;background:var(--input-bg);border-radius:5px;padding:8px;white-space:pre-wrap;">—</div>
        <div style="margin-top:10px;">
          <div style="font-size:11px;color:var(--text3);margin-bottom:6px;">Trace Statistics</div>
          <div id="stats-readout" style="font-family:var(--mono);font-size:11px;color:var(--text2);background:var(--input-bg);border-radius:5px;padding:8px;white-space:pre-wrap;">Select a trace to see stats.</div>
        </div>
      </div>
    </div>

  </div><!-- end side-panel -->
</div><!-- end app -->

<div id="toast"></div>

<script>
/* ═══════════════════════════════════════════════════════════════
   MatPlotEdit VIEWER — Full JavaScript Engine
═══════════════════════════════════════════════════════════════ */

/* MATPLOTEDIT_DATA_START */
const FIGURE_DATA = {json_str};
/* MATPLOTEDIT_DATA_END */

// ── State ──
let state = JSON.parse(JSON.stringify(FIGURE_DATA)); // deep clone
let plotlyTraces = [];
let plotlyLayout = {{}};
let plotlyConfig = {{}};
let selectedAxIdx = 0;
let selectedArtistIdx = null;
let annotationList = [];
let isDark = true;
let isUnsaved = false;

// ── Init ──
document.addEventListener('DOMContentLoaded', () => {{
  buildAxesTabs();
  buildArtistList();
  renderFigure();
  populateFigureControls();
  populateAxesControls(0);
  // Hover data
  document.getElementById('plot-container').on('plotly_hover', onPlotHover);
  document.getElementById('plot-container').on('plotly_unhover', () => {{
    document.getElementById('data-readout').textContent = '—';
    document.getElementById('info-bar').textContent = 'Ready';
  }});
}});

// ── Color conversion ──
function hexToRgba(hex, alpha) {{
  if (!hex) return `rgba(128,128,128,${{alpha}})`;
  const r = parseInt(hex.slice(1,3),16);
  const g = parseInt(hex.slice(3,5),16);
  const b = parseInt(hex.slice(5,7),16);
  return `rgba(${{r}},${{g}},${{b}},${{alpha}})`;
}}

function mplColorToHex(c) {{
  if (!c) return '#1f77b4';
  if (c.startsWith('#')) return c.slice(0,7);
  return c;
}}

// ── Build Plotly traces from state ──
function stateToPlotly() {{
  const traces = [];
  const axes_list = state.axes || [];

  // Build traces for each axes
  axes_list.forEach((ax, axIdx) => {{
    const xref = axIdx === 0 ? 'x' : `x${{axIdx+1}}`;
    const yref = axIdx === 0 ? 'y' : `y${{axIdx+1}}`;

    const artists = ax.artists || [];

    // Group bars
    const bars = artists.filter(a => a.type === 'bar');
    const nonBars = artists.filter(a => a.type !== 'bar');

    nonBars.forEach((art, artIdx) => {{
      const trace = artistToTrace(art, xref, yref, axIdx, artIdx);
      if (trace) traces.push(trace);
    }});

    bars.forEach((art, artIdx) => {{
      const trace = barToTrace(art, xref, yref, axIdx, artIdx);
      if (trace) traces.push(trace);
    }});
  }});

  return traces;
}}

function artistToTrace(art, xref, yref, axIdx, artIdx) {{
  const label = art.label && !art.label.startsWith('_') ? art.label : `Trace ${{artIdx+1}}`;
  const visible = art.visible !== false;

  if (art.type === 'line') {{
    const ls = art.linestyle || 'solid';
    const dashMap = {{
      'solid': 'solid', '-': 'solid',
      'dashed': 'dash', '--': 'dash',
      'dotted': 'dot', ':': 'dot',
      'dashdot': 'dashdot', '-.': 'dashdot',
    }};
    const markerMap = {{
      'o': 'circle', 's': 'square', '^': 'triangle-up', 'v': 'triangle-down',
      'd': 'diamond', 'D': 'diamond', '+': 'cross', 'x': 'x', '*': 'star',
      'None': '', 'none': '', '': ''
    }};
    const mode = (art.marker && art.marker !== 'None' && art.marker !== '')
      ? (art.linestyle === 'None' || art.linestyle === '' ? 'markers' : 'lines+markers')
      : 'lines';

    return {{
      type: 'scatter',
      mode: mode,
      name: label,
      x: art.xdata,
      y: art.ydata,
      visible: visible ? true : 'legendonly',
      xaxis: xref,
      yaxis: yref,
      line: {{
        color: mplColorToHex(art.color),
        width: art.linewidth || 2,
        dash: dashMap[ls] || 'solid',
      }},
      marker: {{
        symbol: markerMap[art.marker] || art.marker || 'circle',
        size: art.markersize || 6,
        color: mplColorToHex(art.markerfacecolor) || mplColorToHex(art.color),
        line: {{
          color: mplColorToHex(art.markeredgecolor) || 'rgba(0,0,0,0)',
          width: art.markeredgewidth || 0,
        }},
      }},
      opacity: art.alpha !== null ? art.alpha : 1.0,
      _MatPlotEdit: {{ axIdx, artIdx, artType: 'line' }},
    }};
  }}

  if (art.type === 'scatter') {{
    const fcs = art.facecolors || ['#1f77b4'];
    return {{
      type: 'scatter',
      mode: 'markers',
      name: label,
      x: art.xdata,
      y: art.ydata,
      visible: visible ? true : 'legendonly',
      xaxis: xref,
      yaxis: yref,
      marker: {{
        color: fcs.length === 1 ? mplColorToHex(fcs[0]) : fcs.map(mplColorToHex),
        size: art.sizes ? art.sizes.map(s => Math.sqrt(s) * 0.8) : 8,
        line: {{ color: 'rgba(0,0,0,0)', width: 0 }},
      }},
      opacity: art.alpha !== null ? art.alpha : 1.0,
      _MatPlotEdit: {{ axIdx, artIdx, artType: 'scatter' }},
    }};
  }}

  if (art.type === 'image') {{
    return {{
      type: 'image',
      source: `data:image/png;base64,${{art.data_b64}}`,
      name: label,
      visible: visible,
      xaxis: xref,
      yaxis: yref,
      _MatPlotEdit: {{ axIdx, artIdx, artType: 'image' }},
    }};
  }}

  return null;
}}

function barToTrace(art, xref, yref, axIdx, artIdx) {{
  if (!art.bars || !art.bars.length) return null;
  const bars = art.bars;
  const x = bars.map(b => b.x + b.width / 2);
  const y = bars.map(b => b.height);
  const colors = bars.map(b => mplColorToHex(b.facecolor));
  return {{
    type: 'bar',
    name: art.label || `Bars ${{artIdx+1}}`,
    x: x,
    y: y,
    xaxis: xref,
    yaxis: yref,
    marker: {{
      color: colors,
      line: {{ color: 'rgba(0,0,0,0.2)', width: 1 }},
    }},
    opacity: bars[0]?.alpha || 1.0,
    _MatPlotEdit: {{ axIdx, artIdx, artType: 'bar' }},
  }};
}}

// ── Build Plotly Layout ──
function defaultStateToLayout() {{
  const fig = state.figure;
  const theme = isDark;
  const plotBg = theme ? '#1a2035' : '#ffffff';
  const paperBg = theme ? '#1a1a2e' : '#f0f4f8';
  const fontColor = theme ? '#e8eaf6' : '#1a202c';
  const gridColor = theme ? 'rgba(100,120,160,0.25)' : 'rgba(0,0,0,0.12)';

  const layout = {{
    autosize: true,
    margin: {{ l: 60, r: 30, t: 60, b: 60 }},
    paper_bgcolor: paperBg,
    plot_bgcolor: plotBg,
    font: {{ family: 'Segoe UI, system-ui, sans-serif', color: fontColor, size: 12 }},
    title: {{
      text: fig.title || '',
      font: {{ size: 16, color: fontColor }},
    }},
    showlegend: true,
    legend: {{
      bgcolor: theme ? 'rgba(30,42,69,0.85)' : 'rgba(255,255,255,0.85)',
      bordercolor: theme ? '#2d4a7a' : '#cbd5e0',
      borderwidth: 1,
      font: {{ color: fontColor }},
    }},
    annotations: [],
  }};

  // Each axes → xaxis/yaxis (Plotly uses xaxis, xaxis2, ... for subplots)
  const axes_list = state.axes || [];
  axes_list.forEach((ax, i) => {{
    const xKey = i === 0 ? 'xaxis' : `xaxis${{i+1}}`;
    const yKey = i === 0 ? 'yaxis' : `yaxis${{i+1}}`;

    const xlog = ax.xscale === 'log';
    const ylog = ax.yscale === 'log';

    const axisBase = {{
      showgrid: true,
      gridcolor: gridColor,
      gridwidth: 1,
      linecolor: theme ? '#2d4a7a' : '#cbd5e0',
      linewidth: 1,
      tickfont: {{ color: fontColor, size: 11 }},
      zerolinecolor: theme ? '#2d4a7a' : '#cbd5e0',
      zerolinewidth: 1,
    }};

    layout[xKey] = {{
      ...axisBase,
      title: {{ text: ax.xlabel?.text || '', font: {{ color: fontColor, size: 12 }} }},
      range: ax.xlim ? (xlog ? ax.xlim.map(Math.log10) : ax.xlim) : undefined,
      type: xlog ? 'log' : 'linear',
      domain: i === 0 ? [0, 1] : [ax.position[0], ax.position[0] + ax.position[2]],
    }};

    layout[yKey] = {{
      ...axisBase,
      title: {{ text: ax.ylabel?.text || '', font: {{ color: fontColor, size: 12 }} }},
      range: ax.ylim ? (ylog ? ax.ylim.map(Math.log10) : ax.ylim) : undefined,
      type: ylog ? 'log' : 'linear',
      domain: i === 0 ? [0, 1] : [ax.position[1], ax.position[1] + ax.position[3]],
    }};

    // Individual axis title
    if (ax.title?.text) {{
      layout.annotations.push({{
        text: ax.title.text,
        xref: 'paper', yref: 'paper',
        x: ax.position ? ax.position[0] + ax.position[2]/2 : 0.5,
        y: ax.position ? ax.position[1] + ax.position[3] + 0.02 : 1.02,
        showarrow: false,
        font: {{ size: ax.title.font?.size || 14, color: fontColor }},
        xanchor: 'center',
      }});
    }}
  }});

  // User-added annotations
  annotationList.forEach(ann => {{
    layout.annotations.push({{
      text: ann.text,
      x: ann.x, y: ann.y,
      xref: 'x', yref: 'y',
      showarrow: ann.showarrow || false,
      font: {{ size: ann.size || 12, color: ann.color || fontColor }},
      bgcolor: 'rgba(0,0,0,0.4)',
      borderpad: 4,
    }});
  }});

  return layout;
}}

// ── Render ──
function renderFigure() {{
  plotlyTraces = stateToPlotly();
  plotlyLayout = stateToLayout();
  plotlyConfig = {{
    responsive: true,
    scrollZoom: true,
    displayModeBar: false,
    doubleClick: 'reset+autosize',
  }};

  Plotly.react('plot-container', plotlyTraces, plotlyLayout, plotlyConfig);
}}

// ── Axes Tabs ──
function buildAxesTabs() {{
  const container = document.getElementById('axes-tabs');
  container.innerHTML = '';
  (state.axes || []).forEach((ax, i) => {{
    const btn = document.createElement('div');
    btn.className = 'axes-tab' + (i === 0 ? ' active' : '');
    btn.textContent = `Axes ${{i+1}}`;
    btn.onclick = () => {{
      document.querySelectorAll('.axes-tab').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      selectedAxIdx = i;
      populateAxesControls(i);
    }};
    container.appendChild(btn);
  }});
}}

// ── Artist List ──
function buildArtistList() {{
  const container = document.getElementById('artist-list');
  container.innerHTML = '';
  let globalIdx = 0;

  (state.axes || []).forEach((ax, axIdx) => {{
    (ax.artists || []).forEach((art, artIdx) => {{
      const lbl = art.label && !art.label.startsWith('_') ? art.label : `Trace ${{artIdx+1}}`;
      const color = art.color || (art.facecolors && art.facecolors[0]) || '#1f77b4';
      const item = document.createElement('div');
      item.className = 'artist-item';
      item.dataset.ax = axIdx;
      item.dataset.art = artIdx;
      item.innerHTML = `
        <div class="artist-color-dot" style="background:${{mplColorToHex(color)}}"></div>
        <div class="artist-label">${{lbl}}</div>
        <div class="artist-type">${{art.type}}</div>
      `;
      item.onclick = () => openArtistEditor(axIdx, artIdx, item);
      container.appendChild(item);
      globalIdx++;
    }});
  }});
}}

// ── Artist Editor ──
function openArtistEditor(axIdx, artIdx, itemEl) {{
  // Deselect all
  document.querySelectorAll('.artist-item').forEach(i => i.classList.remove('selected'));
  itemEl.classList.add('selected');

  selectedArtistIdx = {{ axIdx, artIdx }};
  const art = state.axes[axIdx].artists[artIdx];
  const editor = document.getElementById('artist-editor');
  editor.style.display = 'block';

  document.getElementById('artist-editor-title').textContent = `Editing: ${{art.label || 'Trace'}} (${{art.type}})`;
  document.getElementById('ae-label').value = art.label || '';
  document.getElementById('ae-alpha').value = art.alpha !== null && art.alpha !== undefined ? art.alpha : 1.0;
  document.getElementById('ae-visible').checked = art.visible !== false;

  const lineProps = document.getElementById('ae-line-props');
  if (art.type === 'line') {{
    lineProps.style.display = 'block';
    const c = mplColorToHex(art.color || '#1f77b4');
    document.getElementById('ae-color').value = c.slice(0,7);
    document.getElementById('ae-lw').value = art.linewidth || 2;
    const dashMap = {{ 'solid':'-','solid':'solid','--':'dash',':':'dot','dashdot':'dashdot' }};
    const lsMap = {{ '-':'solid','solid':'solid','--':'dash',':':'dot','-.':'dashdot','None':'solid' }};
    document.getElementById('ae-ls').value = lsMap[art.linestyle] || 'solid';
    const markerMap = {{ 'o':'circle','s':'square','^':'triangle-up','v':'triangle-down','d':'diamond','D':'diamond','+':'cross','x':'x','*':'star','None':'','none':'','':'',undefined:'' }};
    document.getElementById('ae-marker').value = markerMap[art.marker] || '';
    document.getElementById('ae-ms').value = art.markersize || 6;
  }} else if (art.type === 'scatter') {{
    lineProps.style.display = 'block';
    const fc = art.facecolors && art.facecolors[0] ? mplColorToHex(art.facecolors[0]) : '#1f77b4';
    document.getElementById('ae-color').value = fc.slice(0,7);
    document.getElementById('ae-lw').style.display = 'none';
    document.getElementById('ae-ls').closest('.field-row').style.display = 'none';
    document.getElementById('ae-ms').value = 8;
  }} else {{
    lineProps.style.display = 'none';
  }}

  // Show stats
  showTraceStats(art);
}}

function showTraceStats(art) {{
  const el = document.getElementById('stats-readout');
  try {{
    if (art.xdata && art.ydata) {{
      const xd = art.xdata.filter(v => v !== null);
      const yd = art.ydata.filter(v => v !== null);
      const xmin = Math.min(...xd).toPrecision(4);
      const xmax = Math.max(...xd).toPrecision(4);
      const ymin = Math.min(...yd).toPrecision(4);
      const ymax = Math.max(...yd).toPrecision(4);
      const ymean = (yd.reduce((a,b)=>a+b,0)/yd.length).toPrecision(4);
      el.textContent = `n = ${{xd.length}} points
x: [${{xmin}}, ${{xmax}}]
y: [${{ymin}}, ${{ymax}}]
y mean: ${{ymean}}`;
    }} else {{
      el.textContent = 'No numeric data.';
    }}
  }} catch(e) {{
    el.textContent = 'Stats unavailable.';
  }}
}}

function closeArtistEditor() {{
  document.getElementById('artist-editor').style.display = 'none';
  document.querySelectorAll('.artist-item').forEach(i => i.classList.remove('selected'));
  selectedArtistIdx = null;
}}

function applyArtistProps() {{
  if (!selectedArtistIdx) return;
  const {{ axIdx, artIdx }} = selectedArtistIdx;
  const art = state.axes[axIdx].artists[artIdx];

  art.label = document.getElementById('ae-label').value;
  art.alpha = parseFloat(document.getElementById('ae-alpha').value);
  art.visible = document.getElementById('ae-visible').checked;

  if (art.type === 'line') {{
    art.color = document.getElementById('ae-color').value;
    art.linewidth = parseFloat(document.getElementById('ae-lw').value);
    const lsRev = {{ 'solid':'solid', 'dash':'--', 'dot':':', 'dashdot':'-.' }};
    art.linestyle = lsRev[document.getElementById('ae-ls').value] || 'solid';
    const markerRev = {{ 'circle':'o','square':'s','triangle-up':'^','triangle-down':'v','diamond':'d','cross':'+','x':'x','star':'*','':'None' }};
    art.marker = markerRev[document.getElementById('ae-marker').value] || 'None';
    art.markersize = parseFloat(document.getElementById('ae-ms').value);
  }} else if (art.type === 'scatter') {{
    const c = document.getElementById('ae-color').value;
    art.facecolors = [c];
  }}

  buildArtistList();
  renderFigure();
  toast('Trace updated');
}}

// ── Figure controls ──
function populateFigureControls() {{
  document.getElementById('fig-title').value = state.figure.title || '';
  const bg = state.figure.facecolor || '#ffffff';
  document.getElementById('fig-bgcolor').value = bg.slice(0,7);
}}

function applyFigureProps() {{
  state.figure.title = document.getElementById('fig-title').value;
  renderFigure();
  toast('Figure updated');
}}

function applyFigBg() {{
  state.figure.facecolor = document.getElementById('fig-bgcolor').value;
  renderFigure();
}}

// ── Axes controls ──
function populateAxesControls(i) {{
  const ax = state.axes[i];
  if (!ax) return;
  document.getElementById('ax-xmin').value = ax.xlim ? ax.xlim[0] : '';
  document.getElementById('ax-xmax').value = ax.xlim ? ax.xlim[1] : '';
  document.getElementById('ax-ymin').value = ax.ylim ? ax.ylim[0] : '';
  document.getElementById('ax-ymax').value = ax.ylim ? ax.ylim[1] : '';
  document.getElementById('ax-xscale').value = ax.xscale || 'linear';
  document.getElementById('ax-yscale').value = ax.yscale || 'linear';
  document.getElementById('ax-title').value = ax.title?.text || '';
  document.getElementById('ax-xlabel').value = ax.xlabel?.text || '';
  document.getElementById('ax-ylabel').value = ax.ylabel?.text || '';
  document.getElementById('ax-title-size').value = ax.title?.font?.size || 14;
  document.getElementById('ax-label-size').value = ax.xlabel?.font?.size || 12;
}}

function applyAxesLimits() {{
  const ax = state.axes[selectedAxIdx];
  if (!ax) return;
  const xmin = parseFloat(document.getElementById('ax-xmin').value);
  const xmax = parseFloat(document.getElementById('ax-xmax').value);
  const ymin = parseFloat(document.getElementById('ax-ymin').value);
  const ymax = parseFloat(document.getElementById('ax-ymax').value);
  if (!isNaN(xmin) && !isNaN(xmax)) ax.xlim = [xmin, xmax];
  if (!isNaN(ymin) && !isNaN(ymax)) ax.ylim = [ymin, ymax];
  ax.xscale = document.getElementById('ax-xscale').value;
  ax.yscale = document.getElementById('ax-yscale').value;
  renderFigure();
  toast('Axes limits applied');
}}

function applyAxesLabels() {{
  const ax = state.axes[selectedAxIdx];
  if (!ax) return;
  if (!ax.title) ax.title = {{ text: '', font: {{}} }};
  if (!ax.xlabel) ax.xlabel = {{ text: '', font: {{}} }};
  if (!ax.ylabel) ax.ylabel = {{ text: '', font: {{}} }};
  ax.title.text = document.getElementById('ax-title').value;
  ax.xlabel.text = document.getElementById('ax-xlabel').value;
  ax.ylabel.text = document.getElementById('ax-ylabel').value;
  if (!ax.title.font) ax.title.font = {{}};
  ax.title.font.size = parseInt(document.getElementById('ax-title-size').value);
  if (!ax.xlabel.font) ax.xlabel.font = {{}};
  ax.xlabel.font.size = parseInt(document.getElementById('ax-label-size').value);
  renderFigure();
  toast('Labels applied');
}}

function applyGrid() {{
  renderFigure();
}}

function applyStyle() {{
  renderFigure();
}}

// ── Override layout with editor values live ──

// Patch layout with editor settings before render
function stateToLayout() {{
  const layout = defaultStateToLayout();
  const gridStyleMap = {{ 'dot': 'dot', 'dash': 'dash', 'solid': 'solid', 'dashdot': 'dashdot' }};
  const gridStyle = gridStyleMap[document.getElementById('ax-grid-style')?.value] || 'dot';
  const gridAlpha = parseFloat(document.getElementById('ax-grid-alpha')?.value || 0.3);
  const gridColor = document.getElementById('ax-grid-color')?.value || '#888888';
  const showXGrid = document.getElementById('ax-xgrid')?.checked !== false;
  const showYGrid = document.getElementById('ax-ygrid')?.checked !== false;
  const gridRgba = hexToRgba(gridColor, gridAlpha);
  const showLegend = document.getElementById('ax-legend')?.checked !== false;
  const legendPos = document.getElementById('ax-legend-pos')?.value || 'topright';
  const plotBg = document.getElementById('ax-plotbg')?.value;
  const paperBg = document.getElementById('ax-paperbg')?.value;
  const tickSize = parseInt(document.getElementById('ax-tick-size')?.value || 11);

  const legendMap = {{
    'topleft': {{x:0.01,y:0.99,xanchor:'left',yanchor:'top'}},
    'topright': {{x:0.99,y:0.99,xanchor:'right',yanchor:'top'}},
    'bottomleft': {{x:0.01,y:0.01,xanchor:'left',yanchor:'bottom'}},
    'bottomright': {{x:0.99,y:0.01,xanchor:'right',yanchor:'bottom'}},
    'top': {{x:0.5,y:0.99,xanchor:'center',yanchor:'top'}},
    'bottom': {{x:0.5,y:0.01,xanchor:'center',yanchor:'bottom'}},
  }};

  layout.showlegend = showLegend;
  Object.assign(layout.legend || {{}}, legendMap[legendPos] || {{}});
  if (plotBg) layout.plot_bgcolor = plotBg;
  if (paperBg) layout.paper_bgcolor = paperBg;

  // Apply grid settings to all axes
  ['xaxis','yaxis','xaxis2','yaxis2','xaxis3','yaxis3'].forEach(k => {{
    if (layout[k]) {{
      layout[k].showgrid = k.startsWith('x') ? showXGrid : showYGrid;
      layout[k].gridcolor = gridRgba;
      layout[k].griddash = gridStyle;
      layout[k].tickfont = {{ ...layout[k].tickfont, size: tickSize }};
    }}
  }});

  return layout;
}}

// ── Annotations ──
function addAnnotation() {{
  const text = document.getElementById('ann-text').value.trim();
  const x = parseFloat(document.getElementById('ann-x').value);
  const y = parseFloat(document.getElementById('ann-y').value);
  const color = document.getElementById('ann-color').value;
  const size = parseInt(document.getElementById('ann-size').value);
  if (!text) {{ toast('Enter annotation text first'); return; }}
  if (isNaN(x) || isNaN(y)) {{ toast('Enter valid X and Y position'); return; }}
  const ann = {{ text, x, y, color, size, showarrow: true }};
  annotationList.push(ann);
  renderFigure();
  buildAnnList();
  document.getElementById('ann-text').value = '';
  markUnsaved();
  toast('Annotation added');
}}

function buildAnnList() {{
  const container = document.getElementById('ann-list');
  container.innerHTML = '';
  annotationList.forEach((ann, i) => {{
    const el = document.createElement('div');
    el.className = 'artist-item';
    el.innerHTML = `
      <div class="artist-label">${{ann.text}}</div>
      <div class="artist-type" style="cursor:pointer;color:var(--accent);" onclick="removeAnnotation(${{i}})">✕</div>
    `;
    container.appendChild(el);
  }});
}}

function removeAnnotation(i) {{
  annotationList.splice(i, 1);
  renderFigure();
  buildAnnList();
  markUnsaved();
}}

// ── Hover ──
function onPlotHover(data) {{
  if (!data.points.length) return;
  const pt = data.points[0];
  const x = pt.x !== undefined ? (typeof pt.x === 'number' ? pt.x.toPrecision(5) : pt.x) : '?';
  const y = pt.y !== undefined ? (typeof pt.y === 'number' ? pt.y.toPrecision(5) : pt.y) : '?';
  document.getElementById('data-readout').textContent = `x = ${{x}}\\ny = ${{y}}\\nTrace: ${{pt.data.name || '?'}}`;
  document.getElementById('info-bar').textContent = `x=${{x}}  y=${{y}}`;
}}

// ── Sub-tabs ──
function switchSubTab(el, tabId) {{
  document.querySelectorAll('.sub-tab').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.sub-tab-content').forEach(t => t.classList.remove('active'));
  el.classList.add('active');
  document.getElementById('tab-' + tabId).classList.add('active');
}}

// ── Panel sections ──
function toggleSection(header) {{
  header.classList.toggle('open');
  const body = header.nextElementSibling;
  body.classList.toggle('open');
}}

// ── Reset view ──
function resetView() {{
  Plotly.relayout('plot-container', {{
    'xaxis.autorange': true,
    'yaxis.autorange': true,
  }});
  toast('View reset');
}}

// ── Theme ──
function toggleTheme() {{
  isDark = !isDark;
  document.body.dataset.theme = isDark ? 'dark' : 'light';
  renderFigure();
}}

// ── Export ──
function toggleExportMenu() {{
  document.getElementById('export-menu').classList.toggle('open');
}}
document.addEventListener('click', e => {{
  if (!e.target.closest('.export-wrap')) {{
    document.getElementById('export-menu').classList.remove('open');
  }}
}});

async function exportFig(format) {{
  document.getElementById('export-menu').classList.remove('open');
  const title = (state.figure.title || 'MatPlotEdit_export').replace(/\\s+/g,'_').toLowerCase();

  if (format === 'pdf') {{
    exportPDF(title);
    return;
  }}

  // Use Plotly's built-in image export
  const fmtMap = {{ png:'png', svg:'svg', jpeg:'jpeg', webp:'webp' }};
  const plotlyFmt = fmtMap[format];
  if (!plotlyFmt) return;

  try {{
    const imgUrl = await Plotly.toImage('plot-container', {{
      format: plotlyFmt,
      width: Math.round((state.figure.width_inches || 8) * (state.figure.dpi || 100)),
      height: Math.round((state.figure.height_inches || 6) * (state.figure.dpi || 100)),
    }});
    const a = document.createElement('a');
    a.href = imgUrl;
    a.download = `${{title}}.${{format}}`;
    a.click();
    toast(`Exported as ${{format.toUpperCase()}}`);
  }} catch(e) {{
    toast('Export failed: ' + e.message);
  }}
}}

function exportPDF(title) {{
  // Open print dialog with clean layout
  const html = `<!DOCTYPE html><html><head>
    <style>body{{margin:0;padding:0;background:#fff;}}</style>
  </head><body>
    <div id="p"></div>
    <script src="https://cdn.plot.ly/plotly-2.32.0.min.js"><\\/script>
    <script>
      const data = ${{JSON.stringify(plotlyTraces)}};
      const layout = ${{JSON.stringify({{...plotlyLayout, paper_bgcolor:'#fff', plot_bgcolor:'#fff', font:{{color:'#000'}}}})}};
      Plotly.newPlot('p', data, layout, {{staticPlot:true,responsive:true}}).then(()=>window.print());
    <\\/script>
  </body></html>`;
  const w = window.open('', '_blank');
  w.document.write(html);
  w.document.close();
  toast('Opening PDF print dialog...');
}}

// ── Save .mpe ──
function saveMatPlotEdit() {{
  // Re-embed the modified state into the HTML template
  const updatedJson = JSON.stringify(state, null, null);
  const currentHtml = document.documentElement.outerHTML;
  const start = '/* MATPLOTEDIT_DATA_START */';
  const end = '/* MATPLOTEDIT_DATA_END */';
  const i0 = currentHtml.indexOf(start);
  const i1 = currentHtml.indexOf(end);
  if (i0 === -1) {{
    toast('Could not locate save markers');
    return;
  }}
  const newHtml = currentHtml.slice(0, i0 + start.length) +
    '\\nconst FIGURE_DATA = ' + updatedJson + ';\\n' +
    currentHtml.slice(i1);

  const blob = new Blob([newHtml], {{ type: 'text/html' }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  const base = (state.figure.title || 'figure').replace(/\\s+/g,'_').toLowerCase();
  a.download = `${{base}}_edited.mpe`;
  a.click();
  isUnsaved = false;
  document.getElementById('unsaved-dot').classList.remove('visible');
  toast('Saved as .mpe');
}}

// ── Unsaved indicator ──
function markUnsaved() {{
  isUnsaved = true;
  document.getElementById('unsaved-dot').classList.add('visible');
}}

// ── Toast ──
function toast(msg) {{
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.add('show');
  setTimeout(() => el.classList.remove('show'), 2200);
}}

// Initial light/dark sync
document.addEventListener('DOMContentLoaded', () => {{
  const axPlotBg = document.getElementById('ax-plotbg');
  const axPaperBg = document.getElementById('ax-paperbg');
  if (axPlotBg) axPlotBg.value = '#1a2035';
  if (axPaperBg) axPaperBg.value = '#1a1a2e';
}});
</script>
</body>
</html>"""

    return html


