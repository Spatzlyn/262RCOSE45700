"""Reproduce the provisional time screen using data_result.md and model_result.md.
No approval, target identity assignment or scoring. Source label frames are one-based.
"""
import csv
import json
from pathlib import Path
from collections import Counter

HERE = Path(__file__).resolve().parent
CONTACT = {"160630": 62, "180227": 74, "181002": None, "190430": 122}
INVALID = {21, 28, 36, 46, 138}  # 160630, v2 location response only


def audit():
    rows = []
    for line in (HERE.parents[2] / "backend/store/track2/items.jsonl").read_text().splitlines():
        item = json.loads(line)
        clip = item["clip_id"].split("_")[2]
        f, fps, contact = item["label_frame"], item["fps"], CONTACT[clip]
        assert f == item["decision_frame_index"] + 1 and fps == 15
        dt = None if contact is None else contact - f
        time = ("unknown" if dt is None else "at_or_after" if dt <= 0
                else "too_early" if dt > 2 * fps else "in_window")
        reason = "ambiguous_person" if clip == "180227" else (
            "check_visibility_and_id" if time == "in_window" else time)
        valid = not (clip == "160630" and f in INVALID)
        rows.append([item["item_id"], f, contact, dt, time, reason, int(valid)])
    assert len({r[0] for r in rows}) == len(rows) == 28
    assert sum(r[-1] for r in rows) == 23
    candidates = [r for r in rows if r[5] == "check_visibility_and_id"]
    assert sorted(r[1] for r in candidates) == [36,39,41,43,46,57]
    assert sum(r[-1] for r in candidates) == 4
    print(Counter(r[5] for r in rows))
    with (HERE / "windows_1209.csv").open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["item_id","label_frame","reported_contact","frames_until_contact",
                         "time_screen","provisional_reason","v2_location_format_valid"])
        writer.writerows(sorted(rows))


if __name__ == "__main__":
    audit()
