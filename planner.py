WEIGHTS = {"space": (0.70, 0.15), "ease": (0.15, 0.70)}
# A 1 KiB Python source file receives an ease factor of 0.5.
EFFORT_MIDPOINT = 1024


def rebuild_ease(effort):
    """Return an ease factor independent of the other candidates."""
    return EFFORT_MIDPOINT / (EFFORT_MIDPOINT + effort)


def rank(rows, priority="space"):
    space_weight, ease_weight = WEIGHTS[priority]
    candidates = [row for row in rows if row["eligible"]]
    largest = max([1] + [row["size"] for row in candidates])
    for row in candidates:
        benefit = row["size"] / largest
        ease = rebuild_ease(row["effort"])
        age = min(1, row["age_days"] / 90)
        local = 0 if row["path"].split("/")[-1] == "node_modules" else 1
        value = space_weight * benefit + ease_weight * ease + 0.05 * age + 0.10 * local
        row["score"] = round(100 * value, 2)
        row["formula"] = (
            f"{space_weight:.0%} size × {benefit:.3f} + {ease_weight:.0%} ease × {ease:.3f}"
            f" + 5% age × {age:.3f} + 10% local rebuild × {local}"
        )
    return sorted(rows, key=lambda r: (-r.get("score", -1), r["path"]))
