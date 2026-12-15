"""Daily challenge: one deterministic unlocked mission per calendar day."""
from .content import unlocked_missions

BONUS_XP = 40


def daily_mission(data, completed_count, day):
    pool = unlocked_missions(data, completed_count)
    return pool[day.toordinal() % len(pool)]


def bonus_key(day):
    return "daily:" + day.isoformat()
