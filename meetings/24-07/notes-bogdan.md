# Meeting Notes 2026-07-31:
- Database processing complete; we will focus on control groups next;
- To be investigated: the database contains some predictive features atm (e.g. is_bad_exit), but the leakage checks fail to filter that out.
- We should also have a histogram plot on the rejected nodes, on how many and how long they stayed undetected.
- Regarding control group: debug their validity on a smaller population; decide the percentage of reusability among control groups (or if they stay exclusive).
- Regarding visualization tools in python,you can find many examples in this gallery. see what fits your data.
- Also regarding visualization: for high-dimensional data, it is common to project it into 2D. Methods for this are PCA and t-SNE (examples also in the notebooks above). In these representations, you can label the rejected nodes with one color and the benign nodes with another color, and visualize how far/close are in the 2D projection
