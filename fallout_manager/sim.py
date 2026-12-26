def number(value, default=0):
    try:
        return float(value)
    except (ValueError, TypeError):
        return default

def calculate(base, mods=()):
    stats = dict(base.get("stats", {}))
    # Normalized catalog uses attacks/second explicitly. Inventory ROF is a display value.
    if "damage" not in stats and "damage_types" in stats:
        stats["damage"] = sum(number(x) for x in stats.get("damage_types", {}).values())
    for mod in mods:
        for effect in mod.get("effects", []):
            key, op, value = effect["stat"], effect["op"], effect["value"]
            if key not in stats and op != "set":
                continue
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
        elif "resistances" in stats and "1" in stats["resistances"]:
            stats["dr"] = number(stats["resistances"]["1"])
    return stats

def result(base, mods=()):
    """Calculate a UI result while retaining field and effect availability."""
    source = dict(base.get("stats", {}))
    values = dict(source)
    field_states = {}
    def valid(value):
        if value is None:
            return False
        if isinstance(value, bool):
            return True
        if isinstance(value, (int, float)):
            import math
            try:
                return math.isfinite(value)
            except OverflowError:
                return False
        return isinstance(value, (str, dict, list))

    def note_field(key, value, changed=False):
        if value is None:
            state = {"status": "missing", "reason": "No catalog value is available for this field."}
        elif not valid(value):
            state = {"status": "unsupported", "reason": "The catalog value is not a supported finite value."}
        else:
            state = {"status": "supported", "reason": "Catalog value is available."}
        if changed:
            state["contributed"] = True
            state["reason"] = "A selected supported effect contributed to this value."
        else:
            state["contributed"] = False
        return state

    for key, value in source.items():
        field_states[key] = note_field(key, value)

    applied_by_stat = set()
    effect_results = []
    for mod in mods:
        compatibility = mod.get("compatibility_status") or "catalog_target_match"
        unverified = compatibility == "unverified_candidate"
        details = []
        applied = False
        unresolved = bool(mod.get("effects_unresolved"))
        effects = mod.get("effects", [])
        if unverified:
            details.append({"status": "unsupported", "contributed": False,
                            "reason": mod.get("compatibility_note") or "Eligibility is unverified; this effect was not applied."})
        else:
            for effect in effects:
                key, op, value = effect.get("stat"), effect.get("op"), effect.get("value")
                if not isinstance(key, str) or op not in ("add", "multiply", "set") or not isinstance(value, (int, float)) or not valid(value):
                    details.append({"stat": key, "status": "unsupported", "contributed": False,
                                    "reason": "Effect operation or value is not supported."})
                    unresolved = True
                    continue
                if op != "set" and (key not in values or not isinstance(values[key], (int, float)) or not valid(values[key])):
                    details.append({"stat": key, "status": "missing", "contributed": False,
                                    "reason": "The base field required by this effect is unavailable."})
                    continue
                old = values.get(key)
                updated = old + value if op == "add" else old * value if op == "multiply" else value
                if not valid(updated):
                    details.append({"stat": key, "status": "unsupported", "contributed": False,
                                    "reason": "The effect result is not a supported finite value."})
                    unresolved = True
                    continue
                values[key] = updated
                applied_by_stat.add(key)
                applied = True
                details.append({"stat": key, "operation": op, "value": value,
                                "status": "supported", "contributed": True,
                                "reason": "Supported effect applied to the projected value."})
        if unresolved and not unverified:
            details.append({"status": "unsupported", "contributed": False,
                            "reason": "One or more effect operations have unresolved semantics."})
        if not effects and not unverified and not unresolved:
            details.append({"status": "missing", "contributed": False,
                            "reason": "No supported effect values were decoded for this selection."})
        status = "unsupported" if unverified else "partial" if unresolved else "supported" if applied else "missing"
        reason = (mod.get("compatibility_note") or "Eligibility is unverified; effects were not applied.") if unverified else (
            "Some effect operations have unresolved semantics." if unresolved else
            "Supported effect values were applied." if applied else
            "No supported effect contributed to a projected value.")
        effect_results.append({"mod_id": mod.get("id"), "name": mod.get("name", "Selected mod"),
                               "compatibility_status": compatibility,
                               "compatibility_reason": mod.get("compatibility_note") or "Selected from this base's catalog target list; in-game compatibility is not verified.",
                               "status": status, "contributed": applied, "reason": reason,
                               "effects": details})

    projected_fields = {key: note_field(key, value, key in applied_by_stat) for key, value in values.items()}
    expected_fields = ("damage", "weight") if base.get("kind") == "weapon" else ("weight",)
    if base.get("kind") in ("armor", "power_armor") and not (
            isinstance(source.get("resistances"), dict) and "1" in source["resistances"]):
        expected_fields += ("physical_resistance",)
    for key in expected_fields:
        if key not in field_states:
            field_states[key] = note_field(key, None)
        if key not in projected_fields:
            projected_fields[key] = note_field(key, None)

    def derive_dps(stats):
        damage = stats.get("damage")
        rate = stats.get("attacks_per_second")
        divisor = 1
        if rate is None:
            rate, divisor = stats.get("fire_rate"), 10
        if not isinstance(damage, (int, float)) or not valid(damage) or not isinstance(rate, (int, float)) or not valid(rate) or rate <= 0:
            return None
        return damage * rate / divisor

    if base.get("kind") == "weapon":
        base_dps = derive_dps(source)
        projected_dps = derive_dps(values)
        field_states["dps"] = ({"status": "supported", "reason": "Calculated from available base damage and rate inputs."}
                               if base_dps is not None else {"status": "missing", "reason": "Damage and a positive supported attack rate are both required."})
        projected_fields["dps"] = ({"status": "supported", "reason": "Calculated from available projected damage and rate inputs.", "contributed": bool(applied_by_stat & {"damage", "attacks_per_second", "fire_rate"})}
                                   if projected_dps is not None else {"status": "missing", "reason": "Projected damage and a positive supported attack rate are both required.", "contributed": False})
        if base_dps is not None: source["dps"] = base_dps
        if projected_dps is not None: values["dps"] = projected_dps
    elif base.get("kind") in ("armor", "power_armor"):
        for stats, states in ((source, field_states), (values, projected_fields)):
            resistance = stats.get("physical_resistance")
            if resistance is None and isinstance(stats.get("resistances"), dict):
                resistance = stats["resistances"].get("1")
            states["dr"] = ({"status": "supported", "reason": "Derived from the available physical resistance value.", "contributed": "physical_resistance" in applied_by_stat}
                            if isinstance(resistance, (int, float)) and valid(resistance) else
                            {"status": "missing", "reason": "No supported physical resistance value is available.", "contributed": False})
            if states["dr"]["status"] == "supported": stats["dr"] = resistance

    base_values = {k: v for k, v in source.items() if k in field_states and field_states[k]["status"] in ("supported", "partial")}
    projected_values = {k: v for k, v in values.items() if k in projected_fields and projected_fields[k]["status"] in ("supported", "partial")}
    return {"base": {"values": base_values, "fields": field_states},
            "effects": effect_results,
            "projected": {"values": projected_values, "fields": projected_fields}}
