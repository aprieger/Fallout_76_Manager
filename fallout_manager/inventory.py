import json
import re

KINDS = ("weapon", "armor", "power_armor")

def parse_inventory(raw):
    data = json.loads(raw.lstrip("\ufeff"))
    chars = data.get("characterInventories")
    if not isinstance(chars, dict):
        raise ValueError("Expected Invent-O-Matic characterInventories JSON")
    result = []
    for character, groups in chars.items():
        for group, items in groups.items():
            if not isinstance(items, list):
                continue
            for item in items:
                if not isinstance(item, dict):
                    continue
                flag = item.get("filterFlag")
                if flag == 4:
                    kind = "weapon"
                elif flag == 8:
                    name = item.get("text", "")
                    # Power armor recognition is a name heuristic; allow manual correction.
                    kind = "power_armor" if re.search(r"\b(T-45|T-51(?:b)?|T-60|T-65|X-01|Ultracite|Excavator|Hellcat|Union|Raider Power|Strangler Heart|Vulcan)\b", name, re.I) else "armor"
                else:
                    continue
                entries = item.get("ItemCardEntries") or []
                stats = {}
                damage, resist = {}, {}
                for entry in entries:
                    if not isinstance(entry, dict):
                        continue
                    key = entry.get("text")
                    value = entry.get("value")
                    dtype = str(entry.get("damageType", 0))
                    if key in ("$dmg", "$dr"):
                        target = damage if key == "$dmg" else resist
                        try:
                            target[dtype] = float(value)
                        except (ValueError, TypeError):
                            pass
                    elif key:
                        stats[key] = value
                if damage: stats["damage_types"] = damage
                if resist: stats["resistances"] = resist
                for key, source in (("damage", "damage"), ("fire_rate", "weaponDisplayRateOfFire"),
                                    ("display_range_exported", "weaponDisplayRange"),
                                    ("display_accuracy_exported", "weaponDisplayAccuracy"),
                                    ("weight_in_stash_exported", "weightInStash"),
                                    ("item_value_exported", "itemValue")):
                    if isinstance(item.get(source), (int, float)):
                        stats[key] = item[source]
                stats["weight"] = item.get("weight")
                stats["legendary_description"] = stats.get("DESC", "")
                result.append({"name": item.get("text", "Unknown"), "kind": kind,
                    "character": character, "container": group, "level": item.get("itemLevel", 0),
                    "count": item.get("count", 1), "stars": item.get("numLegendaryStars", 0),
                    "stats": stats})
    return result
