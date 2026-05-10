"""
demo.py — Full demonstration of MatPlotEdit package.

Run:
    python demo.py

This will generate demo_figure.mpe in the current directory.
Open it in any browser — no Python needed.
"""

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import sys
import os

# Add parent directory to path so we can import matplotedit from source
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotedit

# ── Reproducible randomness ──
np.random.seed(42)

# ── Create a rich multi-panel figure ──
fig = plt.figure(figsize=(14, 9), facecolor='#f8f9fa')
fig.suptitle('MatPlotEdit Demo — Multi-Panel Analysis Dashboard', fontsize=16, fontweight='bold', y=0.98)

gs = gridspec.GridSpec(2, 3, figure=fig, hspace=0.42, wspace=0.35,
                       left=0.07, right=0.97, top=0.92, bottom=0.08)

ax1 = fig.add_subplot(gs[0, 0])
ax2 = fig.add_subplot(gs[0, 1])
ax3 = fig.add_subplot(gs[0, 2])
ax4 = fig.add_subplot(gs[1, 0])
ax5 = fig.add_subplot(gs[1, 1])
ax6 = fig.add_subplot(gs[1, 2])

# ── Panel 1: Multi-line plot ──
x = np.linspace(0, 4 * np.pi, 200)
ax1.plot(x, np.sin(x),          label='sin(x)',    color='#e94560', lw=2)
ax1.plot(x, np.cos(x),          label='cos(x)',    color='#0f8fff', lw=2, linestyle='--')
ax1.plot(x, np.sin(x) * np.exp(-x/10), label='damped', color='#f4a261', lw=2, linestyle='-.')
ax1.set_title('Trigonometric Functions')
ax1.set_xlabel('x (radians)')
ax1.set_ylabel('Amplitude')
ax1.legend(fontsize=8)
ax1.grid(True, alpha=0.25)

# ── Panel 2: Scatter plot ──
n = 120
x2 = np.random.randn(n)
y2 = 0.7 * x2 + np.random.randn(n) * 0.6
colors2 = np.sqrt(x2**2 + y2**2)
sc = ax2.scatter(x2, y2, c=colors2, cmap='plasma', s=55, alpha=0.75, edgecolors='none', label='Samples')
ax2.set_title('Scatter: Correlation')
ax2.set_xlabel('Feature A')
ax2.set_ylabel('Feature B')
ax2.grid(True, alpha=0.25)
fig.colorbar(sc, ax=ax2, label='Distance', shrink=0.8)

# ── Panel 3: Bar chart ──
categories = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun']
values_a   = [23, 31, 18, 42, 35, 27]
values_b   = [15, 22, 30, 19, 28, 36]
x3 = np.arange(len(categories))
w = 0.35
ax3.bar(x3 - w/2, values_a, w, label='Product A', color='#e94560', alpha=0.85)
ax3.bar(x3 + w/2, values_b, w, label='Product B', color='#0f8fff', alpha=0.85)
ax3.set_title('Monthly Sales')
ax3.set_xlabel('Month')
ax3.set_ylabel('Units')
ax3.set_xticks(x3)
ax3.set_xticklabels(categories)
ax3.legend(fontsize=8)
ax3.grid(axis='y', alpha=0.25)

# ── Panel 4: Log-scale line ──
x4 = np.linspace(1, 1000, 400)
ax4.plot(x4, x4**2,         label='x²',       color='#e94560', lw=2)
ax4.plot(x4, x4**1.5,       label='x^1.5',    color='#0f8fff', lw=2, linestyle='--')
ax4.plot(x4, x4 * np.log(x4), label='x·ln(x)', color='#2ec4b6', lw=2, linestyle=':')
ax4.set_xscale('log')
ax4.set_yscale('log')
ax4.set_title('Log-Log Scale')
ax4.set_xlabel('x (log)')
ax4.set_ylabel('y (log)')
ax4.legend(fontsize=8)
ax4.grid(True, which='both', alpha=0.2)

# ── Panel 5: Markers demo ──
x5 = np.linspace(0, 2*np.pi, 12)
markers = ['o', 's', '^', 'D', 'v', 'p']
colors5 = ['#e94560','#0f8fff','#f4a261','#2ec4b6','#a78bfa','#fbbf24']
for i, (m, c) in enumerate(zip(markers, colors5)):
    ax5.plot(x5, np.sin(x5 + i*0.3) + i*0.3,
             marker=m, color=c, lw=1.5, markersize=7,
             label=f'Series {i+1}', alpha=0.85)
ax5.set_title('Marker Styles')
ax5.set_xlabel('x')
ax5.set_ylabel('y')
ax5.legend(fontsize=7, ncol=2)
ax5.grid(True, alpha=0.2)

# ── Panel 6: Histogram-style via bars ──
data6 = np.random.normal(50, 15, 800)
counts, bins = np.histogram(data6, bins=20)
bin_centers = (bins[:-1] + bins[1:]) / 2
ax6.bar(bin_centers, counts, width=(bins[1]-bins[0])*0.9,
        color='#a78bfa', alpha=0.8, edgecolor='#7c3aed', linewidth=0.5,
        label='Frequency')
ax6.axvline(data6.mean(), color='#e94560', lw=2, linestyle='--', label=f'Mean={data6.mean():.1f}')
ax6.set_title('Distribution (Histogram)')
ax6.set_xlabel('Value')
ax6.set_ylabel('Count')
ax6.legend(fontsize=8)
ax6.grid(axis='y', alpha=0.25)

# ── Add a sample annotation ──
ax1.annotate('Peak', xy=(np.pi/2, 1.0), xytext=(np.pi/2 + 0.8, 0.6),
             arrowprops=dict(arrowstyle='->', color='#aaa'),
             fontsize=8, color='#aaa')

# ── Save ──
output = 'demo_figure.mpe'
matplotedit.save(fig, output, open_after=False)

print(f"\n✅ Demo complete!")
print(f"   File: {os.path.abspath(output)}")
print(f"\n   Open it in your browser:")
print(f"   • Double-click the file")
print(f"   • OR: matplotedit open {output}")
print(f"\n   In the viewer you can:")
print(f"   • Pan, zoom, hover for values")
print(f"   • Edit axes limits, labels, scale")
print(f"   • Change trace colors, line styles, markers")
print(f"   • Add annotations")
print(f"   • Export PNG / SVG / JPEG / WebP / PDF")
print(f"   • Save edits as a new .mpe\n")

plt.close(fig)


