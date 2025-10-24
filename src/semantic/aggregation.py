# src/semantic/aggregation.py
from typing import List

def aggregate_cells(cells: List[dict], method="sum"):
    values = [c["value"] for c in cells if isinstance(c.get("value"), (int, float))]
    if not values:
        return None
    if method == "sum":
        return sum(values)
    elif method == "average":
        return sum(values)/len(values)
    elif method == "max":
        return max(values)
    elif method == "min":
        return min(values)
    else:
        raise ValueError(f"Unknown aggregation method: {method}")


def aggregate_cells(results, method="sum"):
    numeric_values = []
    for r in results:
        try:
            val = float(str(r.get("value")).replace(",", "").strip())
            numeric_values.append(val)
        except (ValueError, TypeError):
            continue

    if not numeric_values:
        return None

    if method == "average":
        return sum(numeric_values) / len(numeric_values)
    return sum(numeric_values)
