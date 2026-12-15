"""Achievement rules. Evaluated from stored state, so they are idempotent."""
from .progress import level_for_xp

ACHIEVEMENT_IDS = ["first_steps", "explorer_five", "halfway", "universe_saved", "level_3", "boss_slayer",
                   "perfectionist", "curious", "lab_rat", "streak_3", "daily_hero", "polyglot"]


def evaluate(store, data):
    """Unlocks every achievement whose rule is now true. Returns the newly unlocked ids."""
    missions = data["missions"]
    done = store.completed_ids()
    bosses = {m["id"] for m in missions if m["type"] == "boss"}
    state = {
        "first_steps": len(done) >= 1,
        "explorer_five": len(done) >= 5,
        "halfway": len(done) >= len(missions) // 2,
        "universe_saved": len(done) >= len(missions),
        "level_3": level_for_xp(store.total_xp()) >= 3,
        "boss_slayer": bool(done & bosses),
        "perfectionist": store.three_star_count() >= 1,
        "curious": store.get_flag("curious"),
        "lab_rat": store.get_flag("lab_used"),
        "streak_3": store.streak() >= 3,
        "daily_hero": store.get_flag("daily_claimed"),
        "polyglot": store.get_flag("lang_switched"),
    }
    return [aid for aid in ACHIEVEMENT_IDS if state[aid] and store.unlock(aid)]
