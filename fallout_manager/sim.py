def number(value, default=0):
    try:
        return float(value)
    except (ValueError, TypeError):
        return default

def calculate(base, mods=()):
    stats = dict(base.get("stats", {}))
    # Normalized catalog uses attacks/second explicitly. Inventory ROF is a display value.
    if "damage" not in stats:
        stats["damage"] = sum(number(x) for x in stats.get("damage_types", {}).values())
    for mod in mods:
        for effect in mod.get("effects", []):
            key, op, value = effect["stat"], effect["op"], effect["value"]
            old = number(stats.get(key))
            stats[key] = old + value if op == "add" else old * value if op == "multiply" else value
    if base["kind"] == "weapon":
        if "attacks_per_second" in stats:
            stats["dps"] = number(stats.get("damage")) * number(stats["attacks_per_second"])
        elif number(stats.get("fire_rate")) > 0:
            stats["dps"] = number(stats.get("damage")) * number(stats["fire_rate"]) / 10
            stats["dps_estimated"] = True
    else:
        if "physical_resistance" in stats:
            stats["dr"] = number(stats["physical_resistance"])
        else:
            stats["dr"] = number(stats.get("resistances", {}).get("1"))
    return stats
