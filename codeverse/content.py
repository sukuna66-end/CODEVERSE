"""Content loader. Each programming language is an independent module under content/<id>/."""
import json
import os


def load_language_module(content_dir, lang_id):
    with open(os.path.join(content_dir, lang_id, "missions.json"), encoding="utf-8") as f:
        data = json.load(f)
    data["missions_by_id"] = {m["id"]: m for m in data["missions"]}
    return data


def region_missions(data, region_id):
    return [m for m in data["missions"] if m["region"] == region_id]


def is_region_unlocked(region, completed_count):
    return completed_count >= region["unlock_after"]


def unlocked_missions(data, completed_count):
    open_regions = {r["id"] for r in data["regions"] if is_region_unlocked(r, completed_count)}
    return [m for m in data["missions"] if m["region"] in open_regions]


def next_mission(data, completed_ids):
    for m in unlocked_missions(data, len(completed_ids)):
        if m["id"] not in completed_ids:
            return m
    return None
