from math import sqrt


def trend(values: list[float]) -> dict:
    change = float(values[-1] - values[0])
    return {"direction": "UP" if change > 0 else "DOWN" if change < 0 else "FLAT", "change": change}


def correlation(left: list[float], right: list[float]) -> float:
    left_mean, right_mean = sum(left) / len(left), sum(right) / len(right)
    numerator = sum((x - left_mean) * (y - right_mean) for x, y in zip(left, right))
    denominator = sqrt(sum((x - left_mean) ** 2 for x in left) * sum((y - right_mean) ** 2 for y in right))
    return round(numerator / denominator, 6) if denominator else 0.0


def lag_correlation(left: list[float], right: list[float], lag: int = 1) -> float:
    if lag <= 0 or len(left) <= lag or len(right) <= lag:
        return 0.0
    return correlation(left[:-lag], right[lag:])


def group_mean(values: list[tuple[str, float]]) -> dict:
    groups = {}
    for name, value in values:
        groups.setdefault(name, []).append(value)
    return {name: sum(items) / len(items) for name, items in sorted(groups.items())}


def outliers(values: list[float]) -> list[float]:
    ordered = sorted(values)
    middle = ordered[len(ordered) // 2]
    deviations = sorted(abs(value - middle) for value in values)
    mad = deviations[len(deviations) // 2]
    return [value for value in values if mad == 0 and value != middle or mad and abs(value - middle) > 3 * mad]
