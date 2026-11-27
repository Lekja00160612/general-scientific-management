import matplotlib.pyplot as plt
from research_kit.design_tokens import get_mplstyle_path

plt.style.use(str(get_mplstyle_path('dfg-a4')))
fig, ax = plt.subplots()
ax.plot([1, 2, 4, 8], [1.0, 0.52, 0.27, 0.14], marker='o', label='OKF Pipeline')
ax.set_xlabel('Batch Size')
ax.set_ylabel('Token Cost Ratio')
ax.legend()
fig.savefig('figure.svg')
fig.savefig('preview.png', dpi=300)
