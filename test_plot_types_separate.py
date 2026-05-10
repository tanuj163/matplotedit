"""
Create one .mpe file per plot type for focused viewer testing.

Run:
  python test_plot_types_separate.py
"""

import numpy as np
import matplotlib.pyplot as plt

import matplotedit


def finish_single_axes_figure(fig, ax):
    ax.xaxis.labelpad = 10
    ax.yaxis.labelpad = 10
    fig.subplots_adjust(left=0.16, right=0.96, bottom=0.18, top=0.86)
    return fig


def line_plot():
    x = np.linspace(-2, 2, 80)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(
        x,
        np.sin(np.pi * x),
        label="sine",
        color="#0f77bd",
        linewidth=2.5,
        linestyle="-.",
        marker="o",
        markevery=8,
        markersize=7,
        markerfacecolor="white",
        markeredgecolor="#0f77bd",
        markeredgewidth=1.5,
    )
    ax.plot(
        x,
        np.cos(np.pi * x),
        label="cosine",
        color="#d95319",
        linewidth=2.2,
        linestyle="--",
        marker="s",
        markevery=10,
        markersize=6,
        markerfacecolor="#ffd7c2",
        markeredgecolor="#d95319",
    )
    ax.set_title("Line plot with markers")
    ax.set_xlabel("x")
    ax.set_ylabel("sin(pi x)")
    ax.set_xticks([-2, -1, 0, 1, 2])
    ax.grid(True, alpha=0.4)
    ax.legend( handletextpad=1.2)
    return finish_single_axes_figure(fig, ax)


def scatter_plot():
    rng = np.random.default_rng(11)
    x = rng.normal(size=90)
    y = 0.8 * x + rng.normal(scale=0.45, size=90)
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.scatter(x, y, s=70, c=y, cmap="viridis", edgecolors="#222222", linewidths=0.8, alpha=0.85, label="points")
    ax.set_title("Scatter plot")
    ax.set_xlabel("feature")
    ax.set_ylabel("response")
    ax.grid(True, alpha=0.35)
    ax.legend()
    return finish_single_axes_figure(fig, ax)


def bar_plot():
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(["A", "B", "C", "D"], [12, 19, 7, 15], color="#70ad47", edgecolor="#315a20", linewidth=1.5, hatch="/", label="score")
    ax.set_title("Bar plot")
    ax.set_ylabel("value")
    ax.grid(True, axis="y", alpha=0.35)
    ax.legend()
    return finish_single_axes_figure(fig, ax)


def box_plot():
    rng = np.random.default_rng(12)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.boxplot(
        [rng.normal(0, 1, 80), rng.normal(1, 1.2, 80), rng.normal(2, 0.8, 80)],
        labels=["low", "mid", "high"],
        showmeans=True,
    )
    ax.set_title("Box plot")
    ax.set_ylabel("distribution")
    ax.grid(True, axis="y", alpha=0.35)
    return finish_single_axes_figure(fig, ax)


def image_plot():
    x = np.linspace(-3, 3, 80)
    y = np.linspace(-2, 2, 60)
    xx, yy = np.meshgrid(x, y)
    z = np.sin(xx**2 + yy**2)
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.imshow(z, extent=[x.min(), x.max(), y.min(), y.max()], origin="lower", cmap="plasma", aspect="auto")
    ax.set_title("Image plot")
    ax.set_xlabel("x")
    ax.set_ylabel("y")
    return finish_single_axes_figure(fig, ax)


def text_plot():
    fig, ax = plt.subplots(figsize=(7, 4))
    x = np.linspace(0, 10, 60)
    y = np.exp(-x / 4)
    ax.plot(x, y, label="decay", marker="s", markevery=10)
    ax.text(4.5, 0.65, "Drag this text", fontsize=14, color="#b00020")
    ax.set_title("Text editing test")
    ax.set_xlabel("time")
    ax.set_ylabel("amplitude")
    ax.grid(True, alpha=0.35)
    ax.legend()
    return finish_single_axes_figure(fig, ax)


def subplot_layout_plot():
    rng = np.random.default_rng(21)
    x = np.linspace(0, 8, 80)
    fig, axes = plt.subplots(2, 2, figsize=(9, 6), dpi=110)

    ax = axes[0, 0]
    ax.plot(x, np.sin(x), label="sin", linewidth=2.2, marker="o", markevery=12)
    ax.plot(x, np.cos(x), label="cos", linewidth=2.2, linestyle="--", marker="s", markevery=12)
    ax.set_title("Subplot 1: lines")
    ax.set_xlabel("time (s)")
    ax.set_ylabel("signal")
    ax.grid(True, alpha=0.35)
    ax.legend()

    ax = axes[0, 1]
    scatter_x = rng.normal(size=70)
    scatter_y = 0.7 * scatter_x + rng.normal(scale=0.35, size=70)
    ax.scatter(scatter_x, scatter_y, s=55, alpha=0.8, edgecolors="#222222", linewidths=0.7, label="samples")
    ax.set_title("Subplot 2: scatter")
    ax.set_xlabel("feature")
    ax.set_ylabel("response")
    ax.grid(True, alpha=0.35)
    ax.legend()

    ax = axes[1, 0]
    ax.bar(["A", "B", "C", "D"], [9, 14, 7, 12], color="#70ad47", edgecolor="#315a20", label="score")
    ax.set_title("Subplot 3: bars")
    ax.set_xlabel("group")
    ax.set_ylabel("value")
    ax.grid(True, axis="y", alpha=0.35)
    ax.legend()

    ax = axes[1, 1]
    ax.boxplot(
        [rng.normal(0, 1, 60), rng.normal(1, 1.1, 60), rng.normal(2, 0.8, 60)],
        labels=["low", "mid", "high"],
        showmeans=True,
    )
    ax.set_title("Subplot 4: box")
    ax.set_xlabel("case")
    ax.set_ylabel("distribution")
    ax.grid(True, axis="y", alpha=0.35)

    for ax in axes.ravel():
        ax.xaxis.labelpad = 10
        ax.yaxis.labelpad = 10

    fig.suptitle("Multi-axes layout test")
    fig.subplots_adjust(left=0.10, right=0.97, bottom=0.10, top=0.90, wspace=0.34, hspace=0.48)
    return fig


def main():
    demos = {
        "MatPlotEdit_demo_line.mpe": line_plot(),
        "MatPlotEdit_demo_scatter.mpe": scatter_plot(),
        "MatPlotEdit_demo_bar.mpe": bar_plot(),
        "MatPlotEdit_demo_box.mpe": box_plot(),
        "MatPlotEdit_demo_image.mpe": image_plot(),
        "MatPlotEdit_demo_text.mpe": text_plot(),
        "MatPlotEdit_demo_subplots.mpe": subplot_layout_plot(),
    }
    for filename, fig in demos.items():
        matplotedit.save(fig, filename)
        plt.close(fig)
        print(f"Created {filename}")


if __name__ == "__main__":
    main()


