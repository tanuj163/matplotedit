import numpy as np
import matplotlib.pyplot as plt
import matplotedit

# -------------------------
# Create some example data
# -------------------------
np.random.seed(42)

x = np.linspace(0, 10, 200)
y1 = np.sin(x)
y2 = np.cos(x)
y3 = np.exp(-x / 4) * np.sin(2 * x)

# Scatter plot data
x_scatter = np.random.normal(5, 1.5, 80)
y_scatter = 0.8 * x_scatter + np.random.normal(0, 1.2, 80)

# Bar chart data
months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun']
sales_a = [20, 35, 30, 35, 27, 40]
sales_b = [25, 32, 34, 20, 25, 38]

# -------------------------
# Build a figure with subplots
# -------------------------
fig, axes = plt.subplots(2, 2, figsize=(12, 8))
fig.suptitle("Complex Editable Demo Figure", fontsize=16, fontweight='bold')

# ---- Plot 1: line plot (Sine and Cosine) ----
ax = axes[0, 0]
ax.plot(x, y1, label='sin(x)', color='blue', linewidth=2)
ax.plot(x, y2, label='cos(x)', color='red', linewidth=2, linestyle='--')
ax.set_title("Sine and Cosine Waves")
ax.set_xlabel("X Axis")
ax.set_ylabel("Y Axis")
ax.legend()
ax.grid(True, alpha=0.3)

# ---- Plot 2: scatter plot ----
ax = axes[0, 1]
sc = ax.scatter(x_scatter, y_scatter, c=y_scatter, cmap='viridis', s=60, alpha=0.8, label='Points')
ax.set_title("Scatter Plot")
ax.set_xlabel("Feature X")
ax.set_ylabel("Feature Y")
ax.legend()
ax.grid(True, alpha=0.3)

# ---- Plot 3: bar chart ----
ax = axes[1, 0]
bar_x = np.arange(len(months))
width = 0.35
ax.bar(bar_x - width/2, sales_a, width, label='Product A', color='orange')
ax.bar(bar_x + width/2, sales_b, width, label='Product B', color='green')
ax.set_title("Monthly Sales")
ax.set_xlabel("Month")
ax.set_ylabel("Units Sold")
ax.set_xticks(bar_x)
ax.set_xticklabels(months)
ax.legend()
ax.grid(True, axis='y', alpha=0.3)

# ---- Plot 4: damped oscillation ----
ax = axes[1, 1]
ax.plot(x, y3, label='Damped Wave', color='purple', linewidth=2, marker='o', markevery=20)
ax.set_title("Damped Oscillation")
ax.set_xlabel("Time")
ax.set_ylabel("Amplitude")
ax.legend()
ax.grid(True, alpha=0.3)

plt.tight_layout(rect=[0, 0, 1, 0.96])

# -------------------------
# Add Annotations and Text
# -------------------------
fig.text(0.5, 0.03, 'This is an overall figure annotation', ha='center', fontsize=12)
axes[0, 0].annotate('Peak of sine', xy=(5, 1), xytext=(5, 1.5),
                    arrowprops=dict(facecolor='black', arrowstyle='->'),
                    fontsize=10, color='blue')

# -------------------------
# Save as editable HTML
# -------------------------
matplotedit.save(fig, "complex_editable_demo.html", open_after=True)

