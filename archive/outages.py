"""Build data/outages.csv: one row per NYC subway suspension since April 2020.

  python outages.py             use the saved alerts, downloading them if needed
  python outages.py --refresh   download the alerts again

Source: MTA Service Alerts, https://data.ny.gov/d/7kct-peq7
All times are when the MTA posted an alert, not when trains stopped or started.

Columns
  event_id          the MTA's id for the incident
  lines_suspended   lines the text says had no service (blank if unreadable)
  lines_listed      every line the MTA tagged, including ones only delayed
  first_alert       first message about the incident
  suspended_at      first message saying service is suspended
  last_suspended    last message saying service is suspended
  service_back      next message, which no longer says so (blank if unknown)
  minutes_min       suspended_at to last_suspended
  minutes_max       suspended_at to service_back (blank if unknown)
  end_clear         yes or no: did a later message show the suspension was over?
  cause             a guess from keywords in the text
  maybe_planned     yes or no: does the text mention planned work or maintenance?
  updates           number of messages
  text              the first suspension message
"""
import csv
import json
import re
import sys
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

API = "https://data.ny.gov/resource/7kct-peq7.json"
DATA = Path(__file__).parent / "data"
ALERTS_PATH = DATA / "suspension_alerts.json"
CSV_PATH = DATA / "outages.csv"

# Phrases that mean "no service": "No M between...", "J M trains are suspended".
# Each captures the words that should contain the line names.
NO_SERVICE = [
    re.compile(r"\b(?:No|no) ((?:[\w/-]+-bound |northbound |southbound |uptown |downtown )?"
               r"(?:(?:[A-Z]|\d)X?\b[ ,/]*(?:and |or )?)+)"),
    re.compile(r"((?:\b(?:[A-Z]|\d)X?\b[ ,/]*(?:and |or )?)+)(?:express )?(?:trains? )?(?:service )?"
               r"(?:is|are|remains?|has been|have been) (?:(?:\w+ )?suspended|not running)"),
]

# The first match wins, so specific causes come before general ones.
CAUSES = [
    ("person struck", r"struck by a train|hit by a train"),
    ("weather", r"weather|snow|flood|storm|high winds|heavy rain|\bice\b|hurricane"),
    ("medical", r"medical|\bEMS\b"),
    ("fire or smoke", r"FDNY|smoke|\bfire\b"),
    ("police or person on tracks", r"NYPD|police|on the tracks at|unauthorized|disruptive"),
    ("signal", r"signal"),
    ("switch", r"switch"),
    ("power", r"power|third.rail|electrical"),
    ("train problem", r"brakes|mechanical|door problem|stalled|derail|disabled train"),
    ("track or debris", r"\brail\b|track|debris|tree"),
    ("crew", r"crews? (?:we have )?available|crew shortage"),
]
PLANNED = re.compile(r"planned|maintenance|scheduled work|track replacement", re.I)
INTERNAL = re.compile(r"screens?[ -]only|do not post|copy into main post", re.I)
MAX_GAP = timedelta(hours=24)  # after a longer silence, later messages aren't trusted
SHUTTLES = {"H", "FS", "GS"}  # riders and alert text call all three "S"


def query(soql):
    url = API + "?" + urllib.parse.urlencode({"$query": soql})
    with urllib.request.urlopen(url, timeout=120) as response:
        return json.load(response)


def download(refresh=False):
    """Every message about every subway incident that included a suspension."""
    if refresh or not ALERTS_PATH.exists():
        print("Downloading MTA alerts...")
        events = [r["event_id"] for r in query(
            "select event_id where agency='NYCT Subway' and "
            "status_label like '%suspended%' group by event_id limit 50000")]

        def get(ids):
            id_list = ",".join(f"'{i}'" for i in ids)
            return query("select event_id, update_number, date, status_label, affected, header "
                         f"where agency='NYCT Subway' and event_id in ({id_list}) limit 50000")

        batches = [events[i:i + 150] for i in range(0, len(events), 150)]
        with ThreadPoolExecutor(5) as pool:
            alerts = [a for batch in pool.map(get, batches) for a in batch]
        DATA.mkdir(exist_ok=True)
        ALERTS_PATH.write_text(json.dumps(alerts), encoding="utf-8")
    return json.loads(ALERTS_PATH.read_text(encoding="utf-8"))


def text_of(alert):
    return " ".join(alert.get("header", "").split())


def listed_lines(alert):
    return {x.strip() for x in alert["affected"].split("|")}


def suspended_lines(alert):
    """Lines the text says have no service, limited to lines the MTA tagged."""
    listed = listed_lines(alert)
    found = set()
    for pattern in NO_SERVICE:
        for words in pattern.findall(text_of(alert)):
            found |= set(re.findall(r"\b(?:[A-Z]|\d)X?\b", words))
    if re.search(r"\bSIR\b.*(suspended|not running)", text_of(alert)):
        found.add("SI")
    if "S" in found:
        found |= listed & SHUTTLES
    return found & listed


def is_suspended(alert):
    """Trust the MTA's label, but also catch text that still says 'no service'."""
    return "suspended" in alert["status_label"] or bool(suspended_lines(alert))


def find_cause(*texts):
    """Try each text in turn, so the suspension message beats later ones."""
    for text in texts:
        for name, pattern in CAUSES:
            if re.search(pattern, text, re.I):
                return name
    return "unknown"


def summarize(event_id, alerts):
    """Turn all messages about one incident into one row, or None if every
    suspension message was internal to the MTA."""
    alerts = [a for a in alerts if not INTERNAL.search(text_of(a))]
    alerts.sort(key=lambda a: (a["date"], int(a["update_number"])))
    times = [datetime.fromisoformat(a["date"]) for a in alerts]
    down = [i for i, a in enumerate(alerts) if is_suspended(a)]
    if not down:
        return None

    # Stop at the first long silence after the suspension begins.
    first = down[0]
    for i in range(first + 1, len(alerts)):
        if times[i] - times[i - 1] > MAX_GAP:
            alerts, times = alerts[:i], times[:i]
            down = [d for d in down if d < i]
            break
    last = down[-1]

    # "No scheduled service" (e.g. overnight) doesn't mean service came back.
    back = None
    if last + 1 < len(alerts) and "no-scheduled-service" not in alerts[last + 1]["status_label"]:
        back = times[last + 1]

    everything = " ".join(text_of(a) for a in alerts)
    lines = set().union(*(suspended_lines(alerts[i]) for i in down))
    listed = set().union(*(listed_lines(alerts[i]) for i in down))

    def minutes(end):
        return round((end - times[first]).total_seconds() / 60)

    return {
        "event_id": event_id,
        "lines_suspended": " ".join(sorted(lines)),
        "lines_listed": " ".join(sorted(listed)),
        "first_alert": times[0],
        "suspended_at": times[first],
        "last_suspended": times[last],
        "service_back": back or "",
        "minutes_min": minutes(times[last]),
        "minutes_max": minutes(back) if back else "",
        "end_clear": "yes" if back else "no",
        "cause": find_cause(text_of(alerts[first]), everything),
        "maybe_planned": "yes" if PLANNED.search(everything) else "no",
        "updates": len(alerts),
        "text": text_of(alerts[first]),
    }


def build(alerts):
    events = defaultdict(list)
    for a in alerts:
        events[a["event_id"]].append(a)
    rows = (summarize(e, group) for e, group in events.items())
    return sorted((row for row in rows if row), key=lambda row: row["suspended_at"])


def main():
    rows = build(download("--refresh" in sys.argv))
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} suspensions to {CSV_PATH}")


if __name__ == "__main__":
    main()
