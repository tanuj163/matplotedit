import matplotlib.pyplot as plt
import matplotedit

fig, ax = plt.subplots()
ax.plot([1, 2, 3], [4, 2, 6], label="Data")
ax.legend()

matplotedit.save(fig, "test.mpe", open_after=True)

