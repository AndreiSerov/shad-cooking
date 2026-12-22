"""Теория: список пунктов (theory.toml), журнал разбора (theory.jsonl), статусы и повторение.

Событие журнала:
  {"ts", "item", "action": "studied|quiz|gap", "result": "ok|shaky|forgot"|null,
   "minutes", "source", "confidence", "problem", "note"}

  studied — разобрал пункт (по книге/конспекту/со мной);
  quiz    — блиц-проверка: ok (ответил уверенно), shaky (с запинкой), forgot (не вспомнил);
  gap     — пробел, вскрытый задачей (ошибка «не знал факт»).

Статусы пункта:
  new      — не трогал;
  gap      — пробел вскрыт задачей и ещё не разобран;
  learning — разобран, но ещё не закреплён (первые шаги повторения);
  known    — закреплён (прошёл ≥2 повторения подряд);
  Плюс due — дата следующей проверки, если она назначена.
"""
from __future__ import annotations

import tomllib
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THEORY = ROOT / "theory.toml"
THEORY_LOG = ROOT / "theory.jsonl"

ACTIONS = ("studied", "quiz", "gap")
QUIZ_RESULTS = {"ok": "ответил уверенно", "shaky": "с запинкой", "forgot": "не вспомнил"}
STEPS = [3, 10, 30, 60]          # интервалы повторения теории (дни)
STATUS_RU = {"new": "не разбирал", "gap": "пробел", "learning": "разобрано, закрепить", "known": "знаю"}
KIND_RU = {"def": "определение", "theorem": "теорема", "technique": "приём", "formula": "формула"}


def load_items() -> dict[str, dict]:
    """{id: {id, topic, subtopic, key, name, kind, program, refs}} в порядке файла."""
    if not THEORY.exists():
        return {}
    data = tomllib.loads(THEORY.read_text(encoding="utf-8"))
    out = {}
    for t, subs in data.items():
        for s, v in subs.items():
            for it in v.get("items", []):
                iid = f"{t}.{s}.{it['key']}"
                if iid in out:
                    raise SystemExit(f"theory.toml: дубликат {iid}")
                out[iid] = {
                    "id": iid, "topic": t, "subtopic": f"{t}.{s}", "key": it["key"], "name": it["name"],
                    "kind": it.get("kind", "theorem"), "program": bool(it.get("program", False)), "refs": it.get("refs", ""),
                }
    return out


def states(items: dict, log: list[dict], today: date | None = None) -> dict[str, dict]:
    today = today or date.today()
    by = defaultdict(list)
    for e in log:
        by[e["item"]].append(e)
    out = {}
    for iid in items:
        ev = sorted(by.get(iid, []), key=lambda e: e["ts"])
        status, step, due = "new", None, None
        last_study = None
        minutes = 0
        for e in ev:
            minutes += e.get("minutes") or 0
            d = date.fromisoformat(e["ts"][:10])
            if e["action"] == "gap":
                status, step = "gap", None
            elif e["action"] == "studied":
                last_study = e["ts"]
                status, step = "learning", 0
            elif e["action"] == "quiz":
                r = e.get("result")
                if r == "forgot":
                    status, step = ("gap" if last_study is None else "learning"), 0
                elif r == "shaky":
                    status = "learning"
                    step = 0 if step is None else step
                else:  # ok
                    step = 0 if step is None else min(step + 1, len(STEPS) - 1)
                    status = "known" if step >= 2 else "learning"
            if step is not None:
                due = (d + timedelta(days=STEPS[step])).isoformat()
        if status == "gap":
            due = today.isoformat()  # пробел — закрыть как можно скорее
        out[iid] = {
            "status": status, "step": step, "due": due,
            "overdue_days": (today - date.fromisoformat(due)).days if due else None,
            "events": len(ev), "minutes": minutes,
            "last": ev[-1]["ts"] if ev else None,
            "gaps": sum(1 for e in ev if e["action"] == "gap"),
            "problems": sorted({e["problem"] for e in ev if e.get("problem")}),
        }
    return out


def coverage(items: dict, st: dict) -> dict[str, dict]:
    """По подтемам: всего / разобрано / знаю / пробелов / к повтору."""
    out = defaultdict(lambda: {"total": 0, "program": 0, "studied": 0, "known": 0, "gaps": 0, "due": 0})
    for iid, it in items.items():
        c = out[it["subtopic"]]
        s = st[iid]
        c["total"] += 1
        c["program"] += it["program"]
        c["studied"] += s["status"] in ("learning", "known")
        c["known"] += s["status"] == "known"
        c["gaps"] += s["status"] == "gap"
        c["due"] += bool(s["due"] and s["overdue_days"] >= 0)
    return dict(out)
