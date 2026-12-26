"""Preference keys for Foundation. Never resolve a key to a location."""
from collections import Counter
from uuid import UUID, uuid4


def uid(obj):
    raw = obj.get("bm_id")
    if isinstance(raw, str):
        try:
            value = UUID(raw)
            if value.int:
                return value.hex
        except ValueError:
            pass
    return None


def preference_keys(objects):
    """Quarantine ambiguous IDs, including copies outside the camera view."""
    pairs = [(obj.name, uid(obj), "bm_id" in obj) for obj in objects if obj.type == "MESH"]
    counts = Counter(value for _, value, _ in pairs)
    # Preserve old profiles for untagged scenes. Reserve the UUID namespace.
    return {name: ("bm:" + value if value and counts[value] == 1 else None)
            if tagged or name.startswith("bm:") else name
            for name, value, tagged in pairs}


def assign_ids(objects):
    """Authoring only. Re-key every ambiguous copy instead of guessing ownership."""
    meshes = [o for o in objects if o.type == "MESH"]
    keys = preference_keys(meshes)
    changed = 0
    for obj in meshes:
        if (not uid(obj) or keys[obj.name] is None) and not obj.library:
            obj["bm_id"] = uuid4().hex
            changed += 1
    return changed
