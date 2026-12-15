"""Persistent progress and settings (SQLite, local only)."""
import sqlite3


def xp_for_level(level):
    return 100 * (level - 1) ** 2


def level_for_xp(xp):
    level = 1
    while xp >= xp_for_level(level + 1):
        level += 1
    return level


def level_progress(xp):
    level = level_for_xp(xp)
    base = xp_for_level(level)
    return level, xp - base, xp_for_level(level + 1) - base


def stars_for(code, par_lines):
    """Stars reward concise solutions only. Using hints never lowers the reward."""
    n = len([l for l in code.splitlines() if l.strip() and not l.strip().startswith("#")])
    if n <= par_lines:
        return 3
    return 2 if n <= par_lines * 2 else 1


class ProgressStore:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(
            "CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);"
            "CREATE TABLE IF NOT EXISTS missions(mission_id TEXT PRIMARY KEY,"
            " stars INTEGER NOT NULL, xp_awarded INTEGER NOT NULL);"
            "CREATE TABLE IF NOT EXISTS bonus(key TEXT PRIMARY KEY, xp INTEGER NOT NULL);"
            "CREATE TABLE IF NOT EXISTS achievements(id TEXT PRIMARY KEY);"
            "CREATE TABLE IF NOT EXISTS projects(name TEXT PRIMARY KEY, code TEXT NOT NULL);")

    def close(self):
        self.db.close()

    def get_setting(self, key, default=None):
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row[0] if row else default

    def set_setting(self, key, value):
        self.db.execute("INSERT OR REPLACE INTO settings(key, value) VALUES(?, ?)", (key, value))
        self.db.commit()

    def record_completion(self, mission_id, xp, stars):
        """Returns XP gained now. XP is paid once; stars keep the best result."""
        row = self.db.execute("SELECT stars FROM missions WHERE mission_id=?", (mission_id,)).fetchone()
        if row is None:
            self.db.execute("INSERT INTO missions VALUES(?, ?, ?)", (mission_id, stars, xp))
            self.db.commit()
            return xp
        if stars > row[0]:
            self.db.execute("UPDATE missions SET stars=? WHERE mission_id=?", (stars, mission_id))
            self.db.commit()
        return 0

    def total_xp(self):
        base = self.db.execute("SELECT COALESCE(SUM(xp_awarded), 0) FROM missions").fetchone()[0]
        extra = self.db.execute("SELECT COALESCE(SUM(xp), 0) FROM bonus").fetchone()[0]
        return base + extra

    def add_bonus(self, key, xp):
        """Idempotent bonus XP (e.g. the daily challenge). Returns XP gained now."""
        if self.db.execute("SELECT 1 FROM bonus WHERE key=?", (key,)).fetchone():
            return 0
        self.db.execute("INSERT INTO bonus VALUES(?, ?)", (key, xp))
        self.db.commit()
        return xp

    def has_bonus(self, key):
        return self.db.execute("SELECT 1 FROM bonus WHERE key=?", (key,)).fetchone() is not None

    def completed_ids(self):
        return {r[0] for r in self.db.execute("SELECT mission_id FROM missions")}

    def three_star_count(self):
        return self.db.execute("SELECT COUNT(*) FROM missions WHERE stars>=3").fetchone()[0]

    def unlock(self, achievement_id):
        """True only the first time an achievement is unlocked."""
        if self.db.execute("SELECT 1 FROM achievements WHERE id=?", (achievement_id,)).fetchone():
            return False
        self.db.execute("INSERT INTO achievements VALUES(?)", (achievement_id,))
        self.db.commit()
        return True

    def unlocked_achievements(self):
        return {r[0] for r in self.db.execute("SELECT id FROM achievements")}

    def get_flag(self, name):
        return self.get_setting("flag:" + name, "0") == "1"

    def set_flag(self, name):
        self.set_setting("flag:" + name, "1")

    def touch_day(self, day):
        """Record play on `day` (a datetime.date). Returns the current streak length."""
        last = self.get_setting("last_day")
        streak = int(self.get_setting("streak", "0"))
        today = day.isoformat()
        if last == today:
            return streak
        if last and (day - __import__("datetime").date.fromisoformat(last)).days == 1:
            streak += 1
        else:
            streak = 1
        self.set_setting("last_day", today)
        self.set_setting("streak", str(streak))
        return streak

    def streak(self):
        return int(self.get_setting("streak", "0"))

    def save_project(self, name, code):
        self.db.execute("INSERT OR REPLACE INTO projects(name, code) VALUES(?, ?)", (name, code))
        self.db.commit()

    def load_project(self, name):
        row = self.db.execute("SELECT code FROM projects WHERE name=?", (name,)).fetchone()
        return row[0] if row else None

    def project_names(self):
        return [r[0] for r in self.db.execute("SELECT name FROM projects ORDER BY name")]

    def stars(self, mission_id):
        row = self.db.execute("SELECT stars FROM missions WHERE mission_id=?", (mission_id,)).fetchone()
        return row[0] if row else 0

    def completed_count(self):
        return self.db.execute("SELECT COUNT(*) FROM missions").fetchone()[0]

    def reset_progress(self):
        """Deletes progress, bonuses, achievements, flags and streak. Keeps settings and projects."""
        for table in ("missions", "bonus", "achievements"):
            self.db.execute("DELETE FROM " + table)
        self.db.execute("DELETE FROM settings WHERE key LIKE 'flag:%' OR key IN ('streak', 'last_day')")
        self.db.commit()


ACCENTS = [("cyan", 1), ("pink", 2), ("green", 3), ("amber", 4), ("purple", 5)]


def accent_unlocked(name, level):
    return any(n == name and level >= lv for n, lv in ACCENTS)
