"""
Comprehensive MatPlotEdit test/demo file.

Creates:
  1. MatPlotEdit_all_plots.mpe      - line, scatter, box, bar, image, annotation
  2. MatPlotEdit_matlab_style.mpe   - MATLAB-style stacked axes using explicit positions

Run:
  python test_all_plots.py

Open:
  matplotedit open MatPlotEdit_all_plots.mpe
  matplotedit open MatPlotEdit_matlab_style.mpe
"""

import numpy as np
import matplotlib.pyplot as plt

import matplotedit


def make_all_plots_demo():
    rng = np.random.default_rng(7)
    fig, axes = plt.subplots(2, 3, figsize=(14, 8), dpi=110)
    fig.suptitle("MatPlotEdit all plot types test", fontsize=18, fontname="Times New Roman")

    x = np.linspace(0, 10, 120)

    ax = axes[0, 0]
    ax.plot(
        x,
        np.sin(x),
        label="sin(x)",
        linewidth=2.2,
        color="#0f77bd",
        marker="o",
        markevery=10,
        markersize=7,
        markerfacecolor="#ffffff",
        markeredgecolor="#0f77bd",
        markeredgewidth=1.5,
    )
    ax.plot(
        x,
        np.cos(x),
        label="cos(x)",
        linewidth=2.2,
        linestyle="--",
        color="#d95319",
        marker="s",
        markevery=12,
        markersize=6,
        markerfacecolor="#ffd7c2",
        markeredgecolor="#d95319",
    )
    ax.set_title("Line plot")
    ax.set_xlabel("x")
    ax.set_ylabel("response")
    ax.grid(True, alpha=0.45)
    ax.legend(ncol=2, handletextpad=1.2)

    ax = axes[0, 1]
    xs = rng.normal(size=90)
    ys = 1.8 * xs + rng.normal(scale=0.6, size=90)
    ax.scatter(xs, ys, c=ys, cmap="plasma", s=55, alpha=0.82, label="samples")
    ax.set_title("Scatter plot")
    ax.set_xlabel("feature")
    ax.set_ylabel("target")
    ax.grid(True, alpha=0.35)

    ax = axes[0, 2]
    box_data = [
        rng.normal(10, 1.2, 80),
        rng.normal(12, 1.8, 80),
        rng.normal(9, 0.9, 80),
        rng.normal(14, 2.2, 80),
    ]
    ax.boxplot(box_data, labels=["A", "B", "C", "D"], showmeans=True)
    ax.set_title("Box plot")
    ax.set_ylabel("value")
    ax.grid(True, axis="y", alpha=0.35)

    ax = axes[1, 0]
    categories = ["Q1", "Q2", "Q3", "Q4"]
    values = [12, 18, 11, 22]
    ax.bar(categories, values, color=["#4472c4", "#ed7d31", "#70ad47", "#a5a5a5"], label="revenue")
    ax.set_title("Bar plot")
    ax.set_ylabel("score")
    ax.grid(True, axis="y", alpha=0.35)
    ax.legend()

    ax = axes[1, 1]
    image = np.outer(np.sin(np.linspace(0, 3 * np.pi, 60)), np.cos(np.linspace(0, 3 * np.pi, 80)))
    ax.imshow(image, cmap="viridis", origin="lower", extent=[0, 8, 0, 6], aspect="auto")
    ax.set_title("Image plot")
    ax.set_xlabel("width")
    ax.set_ylabel("height")

    ax = axes[1, 2]
    y = np.exp(-x / 4) * np.sin(2.5 * x)
    ax.plot(x, y, label="damped sine", linewidth=2.2, color="#7030a0", marker="o", markevery=12)
    ax.annotate("click/hover nearby", xy=(2.5, y[30]), xytext=(4.2, 0.65), arrowprops={"arrowstyle": "->"})
    ax.set_title("Annotation + markers")
    ax.set_xlabel("time")
    ax.set_ylabel("amplitude")
    ax.grid(True, alpha=0.35)
    ax.legend()

    for ax in axes.flat:
        ax.xaxis.labelpad = 10
        ax.yaxis.labelpad = 10
        ax.tick_params(labelsize=11)
        for label in ax.get_xticklabels() + ax.get_yticklabels():
            label.set_fontname("Times New Roman")

    fig.tight_layout(rect=[0.02, 0.05, 1, 0.94], pad=2.2)
    return fig


def make_matlab_style_demo():
    x = np.linspace(0, 14, 180)
    y_matrix_1 = np.vstack(
        [
            170 * (1 - np.exp(-x / 4.5)) + 7 * np.sin(1.2 * x),
            145 * (1 - np.exp(-x / 5.5)) + 5 * np.cos(1.5 * x),
            110 * (1 - np.exp(-x / 6.5)) + 3 * np.sin(2.2 * x),
        ]
    ).T
    y_matrix_2 = np.vstack(
        [
            44 * (1 - np.exp(-x / 3.8)),
            37 * (1 - np.exp(-x / 4.8)) + 1.5 * np.sin(x),
            28 * (1 - np.exp(-x / 5.8)) + 1.0 * np.cos(1.4 * x),
        ]
    ).T
    y_matrix_3 = np.vstack(
        [
            0.041 * (1 - np.exp(-x / 4.2)),
            0.033 * (1 - np.exp(-x / 5.3)),
            0.024 * (1 - np.exp(-x / 6.5)),
        ]
    ).T

    fig = plt.figure(figsize=(7.66, 10.93), dpi=100)
    fig.suptitle("MATLAB-style stacked MatPlotEdit example", fontsize=18, fontname="Times New Roman")

    axes_specs = [
        ([0.17, 0.713333333333333, 0.8, 0.256666666666667], y_matrix_1, "Force (nN)", None, [0, 50, 100, 150, 200]),
        ([0.17, 0.406666666666667, 0.8, 0.256666666666667], y_matrix_2, "Area (nm^2)", None, [0, 10, 20, 30, 40, 50]),
        ([0.17, 0.1, 0.8, 0.256666666666667], y_matrix_3, r"$\rho$ (10$^{18}$ m$^{-2}$)", "Compression depth (Angstrom)", [0, 0.01, 0.02, 0.03, 0.04, 0.05]),
    ]
    labels = ["[111]", "[110]", "[001]"]
    styles = ["--", "-.", "-"]
    colors = [(0, 0.447, 0.741), (0.85, 0.325, 0.098), (0, 0, 0)]

    for i, (position, y_matrix, ylabel, xlabel, yticks) in enumerate(axes_specs):
        ax = fig.add_axes(position)
        for col in range(3):
            label = labels[col] if i == 0 else None
            ax.plot(
                x,
                y_matrix[:, col],
                linewidth=2,
                linestyle=styles[col],
                color=colors[col],
                label=label,
            )
        ax.set_xlim(0, 14)
        ax.set_xticks(np.arange(0, 15, 2))
        ax.set_yticks(yticks)
        ax.set_ylabel(ylabel, fontname="Times New Roman", fontsize=20)
        ax.yaxis.labelpad = 10
        if xlabel:
            ax.set_xlabel(xlabel, fontname="Times New Roman", fontsize=20)
            ax.xaxis.labelpad = 10
        ax.grid(True, which="major", alpha=0.6, color=(0.75, 0.75, 0.75))
        ax.minorticks_on()
        ax.grid(True, which="minor", alpha=0.7, color=(0.85, 0.85, 0.85))
        ax.tick_params(labelsize=20, which="both")
        for label in ax.get_xticklabels() + ax.get_yticklabels():
            label.set_fontname("Times New Roman")
        for spine in ax.spines.values():
            spine.set_visible(True)
        if i == 0:
            ax.legend(loc="upper left", bbox_to_anchor=(0.08, 0.98), fontsize=20, frameon=True)

    return fig


def main():
    all_plots = make_all_plots_demo()
    matlab_style = make_matlab_style_demo()

    matplotedit.save(all_plots, "MatPlotEdit_all_plots.mpe")
    matplotedit.save(matlab_style, "MatPlotEdit_matlab_style.mpe")
    print("Created MatPlotEdit_all_plots.mpe")
    print("Created MatPlotEdit_matlab_style.mpe")


if __name__ == "__main__":
    main()


