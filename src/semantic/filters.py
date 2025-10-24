# src/semantic/filters.py
def filter_cells(cells: list, conditions: dict):
    """
    conditions = {"Region": "North", "Category": "Electronics"}
    """
    filtered = []
    for cell in cells:
        include = True
        for key, val in conditions.items():
            # check header_path or concept
            if key in cell.get("header_path", []) or key.lower() in str(cell.get("concept","")).lower():
                if val not in str(cell.get("value","")):
                    include = False
        if include:
            filtered.append(cell)
    return filtered
