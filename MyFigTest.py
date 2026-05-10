import matplotlib.pyplot as plt
import matplotedit

fig, ax = plt.subplots(figsize=(7, 5))
ax.plot([1, 2, 3, 4, 5], [2, 4, 1, 6, 3], label='Series A', color='blue', linewidth=2)
ax.plot([1, 2, 3, 4, 5], [1, 3, 5, 2, 4], label='Series B', color='red', linewidth=2, linestyle='--')

ax.set_title("Simple Editable Figure")
ax.set_xlabel("X Axis")
ax.set_ylabel("Y Axis")
ax.legend()
ax.grid(True, alpha=0.3)

matplotedit.save(fig, "simple_demo.html", open_after=True)

