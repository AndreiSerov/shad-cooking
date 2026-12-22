#!/usr/bin/env python3
"""shad — ядро трекера подготовки к ШАД (только stdlib).

Источники правды (в git):
  problems/**/*.md     задачи с TOML-фронтматтером
  topics.toml          таксономия тем
  attempts.jsonl       журнал попыток
  sessions.jsonl       журнал сессий
  config.toml          настройки (дата экзамена и т.п.)

Производные (не в git): shad.db (SQLite), docs/data.js (данные дашборда).

Команды:
  shad.py build                         пересобрать shad.db и docs/data.js
  shad.py show <id> [--full]            условие (с --full — ответ и решение)
  shad.py pick [--minutes 90] [--mode practice|diagnostic|review|mock] [--topic T]
  shad.py session-start [--mode ...] [--minutes N] [--note ...]
  shad.py log <id> <result> --minutes N [--hints K] [--conf 1-5] [--errors idea,calc] [--note ...]
  shad.py session-end [--note ...]
  shad.py stats                         текстовая сводка: слабые подтемы, повторы
  shad.py due                           очередь повторений на сегодня
  shad.py theory [--sub linalg.eigen] [--status gap]   список теории со статусами
  shad.py theory-log <item> studied|quiz|gap [--result ok|shaky|forgot] [--minutes N] [--source ...]
  shad.py theory-due                    пробелы и повторы теории
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import sqlite3
import sys
import tomllib
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

import theory as th

ROOT = Path(__file__).resolve().parent.parent
PROBLEMS = ROOT / "problems"
ATTEMPTS = ROOT / "attempts.jsonl"
SESSIONS = ROOT / "sessions.jsonl"
DB = ROOT / "shad.db"
DOCS = ROOT / "docs"

RESULTS = {
    # результат: (базовый балл, описание)
    "solved": (1.0, "решил сам"),
    "hint": (0.6, "решил с подсказкой"),
    "partial": (0.35, "решил частично / с ошибкой"),
    "failed": (0.0, "не решил"),
    "peeked": (0.0, "сразу посмотрел решение"),
}
ERRORS = {
    "idea": "не нашёл идею",
    "fact": "не знал факт/теорему",
    "calc": "вычислительная ошибка",
    "rigor": "пробел в строгости/обосновании",
    "misread": "неверно понял условие",
    "time": "не уложился по времени",
}
MODES = ("practice", "diagnostic", "review", "mock")
HALF_LIFE_DAYS = 21          # вес попытки падает вдвое за 3 недели
PRIOR_MEAN, PRIOR_WEIGHT = 0.5, 1.0
SRS_STEPS = [1, 3, 7, 21]    # интервалы повторения (дни) после неудачи
EXAM_PACE_MIN = 30           # ориентир: минут на задачу на экзамене
EXAM_SOURCES = ("supershad", "shad-official")  # реальные варианты вступительных


# ---------------------------------------------------------------- загрузка

@dataclass
class Problem:
    id: str
    path: Path
    meta: dict
    sections: dict[str, str]

    @property
    def subtopics(self) -> list[str]:
        return self.meta.get("subtopics", [])

    @property
    def topics(self) -> list[str]:
        return self.meta.get("topics", []) or sorted({s.split(".")[0] for s in self.subtopics})

    @property
    def difficulty(self) -> int:
        return int(self.meta.get("difficulty") or 0)


def parse_problem(path: Path) -> Problem:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"\+\+\+\n(.*?)\n\+\+\+\n?(.*)", text, re.S)
    if not m:
        raise ValueError(f"{path}: нет фронтматтера +++")
    meta = tomllib.loads(m.group(1))
    sections: dict[str, str] = {}
    cur = None
    for line in m.group(2).splitlines():
        h = re.match(r"^## (.+)$", line)
        if h:
            cur = h.group(1).strip()
            sections[cur] = ""
        elif cur:
            sections[cur] += line + "\n"
    sections = {k: v.strip() for k, v in sections.items()}
    pid = meta.get("id") or path.relative_to(PROBLEMS).with_suffix("").as_posix().replace("/", "-")
    return Problem(pid, path, meta, sections)


def load_problems() -> dict[str, Problem]:
    out = {}
    for p in sorted(PROBLEMS.rglob("*.md")):
        if "assets" in p.parts:
            continue
        pr = parse_problem(p)
        if pr.id in out:
            raise ValueError(f"дубликат id {pr.id}: {p} и {out[pr.id].path}")
        out[pr.id] = pr
    load_links(out)
    return out


def load_links(problems: dict[str, "Problem"]) -> None:
    """links.txt: VARIANT/RELATED id1 id2 ... — симметричные связи, кладутся в meta."""
    path = ROOT / "links.txt"
    if not path.exists():
        return
    var, rel = defaultdict(set), defaultdict(set)
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        parts = line.split("#")[0].split()
        if not parts:
            continue
        kind, ids = parts[0].upper(), parts[1:]
        if kind not in ("VARIANT", "RELATED") or len(ids) < 2:
            raise SystemExit(f"links.txt:{i}: ожидается «VARIANT|RELATED id1 id2 ...»")
        for x in ids:
            if x not in problems:
                raise SystemExit(f"links.txt:{i}: нет задачи {x}")
        tgt = var if kind == "VARIANT" else rel
        for x in ids:
            tgt[x] |= set(ids) - {x}
    for pid, p in problems.items():
        p.meta["variants"] = sorted(var[pid])
        p.meta["related"] = sorted(rel[pid] - var[pid])


def load_topics() -> dict:
    return tomllib.loads((ROOT / "topics.toml").read_text(encoding="utf-8"))


def load_config() -> dict:
    p = ROOT / "config.toml"
    return tomllib.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise SystemExit(f"{path.name}:{i}: битый JSON: {e}")
    return out


def append_jsonl(path: Path, rec: dict) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def parse_ts(s: str) -> datetime:
    return datetime.fromisoformat(s)


# ---------------------------------------------------------------- модель

def attempt_score(a: dict) -> float:
    base = RESULTS[a["result"]][0]
    if a["result"] == "hint":
        base = max(0.3, 0.7 - 0.15 * max(0, int(a.get("hints", 1)) - 1))
    return base


def difficulty_weight(d: int) -> float:
    return {1: 0.75, 2: 1.0, 3: 1.25}.get(d, 1.0)


def mastery(problems: dict[str, Problem], attempts: list[dict], today: date | None = None) -> dict[str, dict]:
    """Уровень владения по подтемам: взвешенное по давности среднее баллов
    со сглаживанием к 0.5 (мало данных → ближе к середине)."""
    today = today or date.today()
    acc: dict[str, dict] = defaultdict(lambda: {"w": 0.0, "ws": 0.0, "n": 0, "last": None, "minutes": 0, "errors": defaultdict(int)})
    for a in attempts:
        p = problems.get(a["problem"])
        if not p:
            continue
        age = (today - parse_ts(a["ts"]).date()).days
        decay = 0.5 ** (max(age, 0) / HALF_LIFE_DAYS)
        s = attempt_score(a)
        # лёгкая задача, решённая сама, говорит меньше; трудная, проваленная — тоже
        w = decay * (difficulty_weight(p.difficulty) if s >= 0.5 else 2 - difficulty_weight(p.difficulty))
        subs = p.subtopics or [f"{t}.?" for t in p.topics]
        for i, st in enumerate(subs):
            k = 1.0 if i == 0 else 0.5  # основная подтема весит больше
            r = acc[st]
            r["w"] += w * k
            r["ws"] += w * k * s
            r["n"] += 1
            r["minutes"] += a.get("minutes") or 0
            ts = a["ts"]
            r["last"] = max(r["last"], ts) if r["last"] else ts
            for e in a.get("errors", []):
                r["errors"][e] += 1
    out = {}
    for st, r in acc.items():
        m = (r["ws"] + PRIOR_MEAN * PRIOR_WEIGHT) / (r["w"] + PRIOR_WEIGHT)
        out[st] = {
            "mastery": round(m, 3),
            "raw": round(r["ws"] / r["w"], 3) if r["w"] else None,
            "evidence": round(r["w"], 2),
            "attempts": r["n"],
            "minutes": r["minutes"],
            "last": r["last"],
            "errors": dict(r["errors"]),
            "level": level(m, r["n"]),
        }
    return out


def level(m: float, n: int) -> str:
    if n == 0:
        return "new"
    if n < 2:
        return "unsure"
    if m < 0.45:
        return "weak"
    if m < 0.72:
        return "ok"
    return "strong"


LEVEL_RU = {"new": "не начато", "unsure": "мало данных", "weak": "слабо", "ok": "средне", "strong": "уверенно"}


def problem_states(problems: dict[str, Problem], attempts: list[dict], today: date | None = None) -> dict[str, dict]:
    """Состояние каждой задачи + интервальное повторение."""
    today = today or date.today()
    by_p: dict[str, list[dict]] = defaultdict(list)
    for a in attempts:
        by_p[a["problem"]].append(a)
    out = {}
    for pid, lst in by_p.items():
        lst.sort(key=lambda a: a["ts"])
        step = None  # индекс в SRS_STEPS; None — не на повторении
        for a in lst:
            ok = a["result"] == "solved"
            if not ok:
                step = 0
            elif step is not None:
                step += 1
                if step >= len(SRS_STEPS):
                    step = None  # выучено
        last = lst[-1]
        due = None
        if step is not None:
            due = (parse_ts(last["ts"]).date() + timedelta(days=SRS_STEPS[step])).isoformat()
        best = max(lst, key=attempt_score)
        out[pid] = {
            "attempts": len(lst),
            "last_result": last["result"],
            "best_result": best["result"],
            "last_ts": last["ts"],
            "first_clean": lst[0]["result"] == "solved",
            "due": due,
            "overdue_days": (today - date.fromisoformat(due)).days if due else None,
            "status": "review" if due else ("done" if any(a["result"] == "solved" for a in lst) else "failed"),
        }
    return out


# ---------------------------------------------------------------- подбор задач

def pick(problems, attempts, minutes=90, mode="practice", topic=None, seed=None) -> list[tuple[Problem, str]]:
    rnd = random.Random(seed)
    states = problem_states(problems, attempts)
    mast = mastery(problems, attempts)
    n_slots = max(1, round(minutes / EXAM_PACE_MIN))
    unseen = [p for p in problems.values() if p.id not in states and p.subtopics and not p.meta.get("duplicate_of")]
    if topic:
        unseen = [p for p in unseen if topic in p.topics or topic in p.subtopics]
    # config.toml: pick_sources = ["supershad"] — сначала прорешиваем эти источники
    all_unseen_ids = {p.id for p in unseen}
    pref = load_config().get("pick_sources")
    if pref and mode != "mock":
        pref_pool = [p for p in unseen if p.meta.get("source") in pref]
        if pref_pool:
            unseen = pref_pool
    chosen: list[tuple[Problem, str]] = []

    def take(p, why):
        if p and all(p.id != c.id for c, _ in chosen):
            chosen.append((p, why))

    if mode == "mock":
        seen_exams = {problems[a["problem"]].meta.get("exam") for a in attempts if a["problem"] in problems}
        exams = sorted({p.meta.get("exam") for p in problems.values()
                        if p.meta.get("source") in EXAM_SOURCES and p.meta.get("stage", "exam") == "exam"} - seen_exams)
        if not exams:
            return []
        ex = exams[-1]  # самый свежий нетронутый вариант
        return [(p, f"пробный экзамен {ex}") for p in sorted(problems.values(), key=lambda p: p.meta.get("number", 0)) if p.meta.get("exam") == ex]

    if mode == "diagnostic":
        tops = [t for t in load_topics()]
        tried_topics = {t for st, v in mast.items() for t in [st.split(".")[0]] if v["attempts"]}
        order = sorted(tops, key=lambda t: (t in tried_topics, rnd.random()))
        for t in order:
            cand = [p for p in unseen if p.topics and p.topics[0] == t and p.difficulty in (1, 2)]
            if cand:
                take(rnd.choice(cand), f"диагностика: {t}")
            if len(chosen) >= n_slots:
                break
        return chosen

    # 1) повторы, у которых подошёл срок (до половины слотов; в review — все)
    due = sorted(
        (pid for pid, s in states.items() if s["due"] and s["overdue_days"] >= 0 and pid in problems),
        key=lambda pid: -states[pid]["overdue_days"],
    )
    limit = n_slots if mode == "review" else max(1, n_slots // 2)
    for pid in due[:limit]:
        take(problems[pid], f"повтор (просрочено на {states[pid]['overdue_days']} дн.)")
    if mode == "review":
        return chosen

    # 2) «ещё такую же»: непройденные варианты/похожие задачи к недавно проваленным
    unseen_ids = all_unseen_ids
    failed_recent = sorted((pid for pid, s in states.items() if s["last_result"] != "solved" and pid in problems),
                           key=lambda pid: states[pid]["last_ts"], reverse=True)
    for pid in failed_recent:
        if len(chosen) >= n_slots - 1:
            break
        src = problems[pid]
        for rid in src.meta.get("variants", []) + src.meta.get("related", []):
            if rid in unseen_ids:
                take(problems[rid], f"похожа на проваленную {pid}")
                break

    # 3) слабые подтемы — новые задачи той же подтемы, лёгкие вперёд
    weak = sorted((st for st, v in mast.items() if v["level"] == "weak" or (v["level"] == "unsure" and v["mastery"] < 0.6)), key=lambda st: mast[st]["mastery"])
    for st in weak:
        if len(chosen) >= n_slots - 1:
            break
        cand = [p for p in unseen if p.subtopics and p.subtopics[0] == st]
        if cand:
            cand.sort(key=lambda p: (p.difficulty, rnd.random()))
            take(cand[0], f"слабая подтема {st} ({mast[st]['mastery']:.2f})")

    # 4) остаток — подтемы, которых ещё не касались, затем любые новые
    touched = set(mast)
    fresh = [p for p in unseen if p.subtopics[0] not in touched]
    rnd.shuffle(fresh)
    rest = [p for p in unseen]
    rnd.shuffle(rest)
    for p in fresh + rest:
        if len(chosen) >= n_slots:
            break
        take(p, "новая подтема" if p.subtopics[0] not in touched else "новая задача")
    return chosen


# ---------------------------------------------------------------- SQLite

SCHEMA = """
CREATE TABLE problems(
  id TEXT PRIMARY KEY, source TEXT, exam TEXT, branch TEXT, year INT, number INT,
  difficulty INT, key_idea TEXT, has_answer INT, has_solution INT, path TEXT,
  statement TEXT, answer TEXT, solution TEXT, url TEXT);
CREATE TABLE problem_links(problem_id TEXT, other_id TEXT, kind TEXT);
CREATE TABLE problem_subtopics(problem_id TEXT, topic TEXT, subtopic TEXT, is_primary INT);
CREATE TABLE topics(topic TEXT, subtopic TEXT, name TEXT, topic_name TEXT);
CREATE TABLE sessions(id TEXT PRIMARY KEY, mode TEXT, started TEXT, ended TEXT, planned_minutes INT, note TEXT);
CREATE TABLE attempts(id INTEGER PRIMARY KEY, ts TEXT, day TEXT, session TEXT, problem_id TEXT, result TEXT,
  score REAL, hints INT, minutes REAL, confidence INT, note TEXT);
CREATE TABLE attempt_errors(attempt_id INT, error TEXT);
CREATE TABLE mastery(subtopic TEXT PRIMARY KEY, topic TEXT, mastery REAL, evidence REAL, attempts INT, minutes REAL, last TEXT, level TEXT);
CREATE TABLE problem_state(problem_id TEXT PRIMARY KEY, attempts INT, last_result TEXT, best_result TEXT, last_ts TEXT, due TEXT, status TEXT);
CREATE TABLE theory_items(id TEXT PRIMARY KEY, topic TEXT, subtopic TEXT, name TEXT, kind TEXT, program INT, refs TEXT);
CREATE TABLE theory_log(id INTEGER PRIMARY KEY, ts TEXT, item_id TEXT, action TEXT, result TEXT, minutes REAL, source TEXT, confidence INT, problem_id TEXT, note TEXT);
CREATE TABLE theory_state(item_id TEXT PRIMARY KEY, status TEXT, step INT, due TEXT, events INT, minutes REAL, last TEXT);
CREATE VIEW v_attempts AS
  SELECT a.*, p.exam, p.difficulty, ps.subtopic, ps.topic, ps.is_primary
  FROM attempts a JOIN problems p ON p.id = a.problem_id
  LEFT JOIN problem_subtopics ps ON ps.problem_id = a.problem_id;
"""


def build_db(problems, attempts, sessions) -> None:
    tmp = DB.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    con.executescript(SCHEMA)
    for p in problems.values():
        sol = "\n\n".join(v for k, v in p.sections.items() if k.startswith("Решение"))
        con.execute(
            "INSERT INTO problems VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (p.id, p.meta.get("source"), p.meta.get("exam"), p.meta.get("branch"), p.meta.get("year"),
             p.meta.get("number"), p.difficulty, p.meta.get("key_idea"), int(bool(p.sections.get("Ответ"))),
             int(bool(sol)), str(p.path.relative_to(ROOT)), p.sections.get("Условие", ""),
             p.sections.get("Ответ", ""), sol, p.meta.get("url")),
        )
        for kind in ("variants", "related"):
            for o in p.meta.get(kind, []):
                con.execute("INSERT INTO problem_links VALUES(?,?,?)", (p.id, o, {"variants": "variant", "related": "related"}[kind]))
        for i, st in enumerate(p.subtopics):
            con.execute("INSERT INTO problem_subtopics VALUES(?,?,?,?)", (p.id, st.split(".")[0], st, int(i == 0)))
    for t, v in load_topics().items():
        for s, name in v.get("sub", {}).items():
            con.execute("INSERT INTO topics VALUES(?,?,?,?)", (t, f"{t}.{s}", name, v.get("name", t)))
    for s in sessions:
        con.execute("INSERT OR REPLACE INTO sessions VALUES(?,?,?,?,?,?)",
                    (s["id"], s.get("mode"), s.get("started"), s.get("ended"), s.get("minutes"), s.get("note")))
    for i, a in enumerate(attempts, 1):
        con.execute("INSERT INTO attempts VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (i, a["ts"], a["ts"][:10], a.get("session"), a["problem"], a["result"], attempt_score(a),
                     a.get("hints", 0), a.get("minutes"), a.get("confidence"), a.get("note")))
        for e in a.get("errors", []):
            con.execute("INSERT INTO attempt_errors VALUES(?,?)", (i, e))
    for st, v in mastery(problems, attempts).items():
        con.execute("INSERT INTO mastery VALUES(?,?,?,?,?,?,?,?)",
                    (st, st.split(".")[0], v["mastery"], v["evidence"], v["attempts"], v["minutes"], v["last"], v["level"]))
    for pid, s in problem_states(problems, attempts).items():
        con.execute("INSERT INTO problem_state VALUES(?,?,?,?,?,?,?)",
                    (pid, s["attempts"], s["last_result"], s["best_result"], s["last_ts"], s["due"], s["status"]))
    items = th.load_items()
    tlog = read_jsonl(th.THEORY_LOG)
    for it in items.values():
        con.execute("INSERT INTO theory_items VALUES(?,?,?,?,?,?,?)",
                    (it["id"], it["topic"], it["subtopic"], it["name"], it["kind"], int(it["program"]), it["refs"]))
    for i, e in enumerate(tlog, 1):
        con.execute("INSERT INTO theory_log VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (i, e["ts"], e["item"], e["action"], e.get("result"), e.get("minutes"), e.get("source"),
                     e.get("confidence"), e.get("problem"), e.get("note")))
    for iid, st in th.states(items, tlog).items():
        con.execute("INSERT INTO theory_state VALUES(?,?,?,?,?,?,?)",
                    (iid, st["status"], st["step"], st["due"], st["events"], st["minutes"], st["last"]))
    con.commit()
    con.close()
    tmp.replace(DB)


# ---------------------------------------------------------------- данные дашборда

def dashboard_data(problems, attempts, sessions) -> dict:
    topics = load_topics()
    cfg = load_config()
    return {
        "generated": now_iso(),
        "config": {"exam_date": cfg.get("exam_date"), "exam_pace_min": EXAM_PACE_MIN, "exam_sources": list(EXAM_SOURCES)},
        "topics": {t: {"name": v.get("name", t), "sub": v.get("sub", {})} for t, v in topics.items()},
        "results": {k: v[1] for k, v in RESULTS.items()},
        "errors": ERRORS,
        "levels": LEVEL_RU,
        "problems": [
            {
                "id": p.id, "source": p.meta.get("source"), "exam": p.meta.get("exam"), "year": p.meta.get("year"),
                "branch": p.meta.get("branch"), "stage": p.meta.get("stage", "exam"), "track": p.meta.get("track"), "number": p.meta.get("number"), "difficulty": p.difficulty,
                "topics": p.topics, "subtopics": p.subtopics, "key_idea": p.meta.get("key_idea", ""), "duplicate_of": p.meta.get("duplicate_of"), "variants": p.meta.get("variants", []), "related": p.meta.get("related", []),
                "statement": p.sections.get("Условие", ""), "answer": p.sections.get("Ответ", ""),
                "solutions": [v for k, v in p.sections.items() if k.startswith("Решение")],
                "assets_base": p.path.parent.relative_to(ROOT).as_posix() + "/", "url": p.meta.get("url"),
            }
            for p in problems.values()
        ],
        "attempts": [dict(a, score=attempt_score(a)) for a in attempts],
        "sessions": sessions,
        "mastery": mastery(problems, attempts),
        "states": problem_states(problems, attempts),
        **theory_data(),
    }


def theory_data() -> dict:
    items = th.load_items()
    tlog = read_jsonl(th.THEORY_LOG)
    st = th.states(items, tlog)
    return {
        "theory": list(items.values()),
        "theory_log": tlog,
        "theory_states": st,
        "theory_coverage": th.coverage(items, st),
        "theory_status_ru": th.STATUS_RU,
        "theory_kind_ru": th.KIND_RU,
        "quiz_results": th.QUIZ_RESULTS,
    }


def build(args=None) -> None:
    problems = load_problems()
    attempts = read_jsonl(ATTEMPTS)
    sessions = read_jsonl(SESSIONS)
    validate(problems, attempts)
    build_db(problems, attempts, sessions)
    DOCS.mkdir(exist_ok=True)
    data = dashboard_data(problems, attempts, sessions)
    (DOCS / "data.js").write_text("window.SHAD = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
    sync_assets()
    untagged = sum(1 for p in problems.values() if not p.subtopics)
    print(f"задач: {len(problems)} (без разметки: {untagged}), попыток: {len(attempts)}, сессий: {len(sessions)}")
    print(f"→ {DB.relative_to(ROOT)}, docs/data.js")


def sync_assets() -> None:
    """Картинки задач копируются в docs/, чтобы дашборд работал на GitHub Pages."""
    import shutil
    for a in PROBLEMS.rglob("assets/*"):
        dst = DOCS / a.relative_to(ROOT)
        if not dst.exists() or dst.stat().st_mtime < a.stat().st_mtime:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(a, dst)


def validate(problems, attempts) -> None:
    topics = load_topics()
    valid = {f"{t}.{s}" for t, v in topics.items() for s in v.get("sub", {})}
    errs = []
    for p in problems.values():
        for st in p.subtopics:
            if st not in valid:
                errs.append(f"{p.id}: неизвестная подтема {st}")
    for i, a in enumerate(attempts, 1):
        if a.get("problem") not in problems:
            errs.append(f"attempts.jsonl:{i}: нет задачи {a.get('problem')}")
        if a.get("result") not in RESULTS:
            errs.append(f"attempts.jsonl:{i}: неизвестный result {a.get('result')}")
        for e in a.get("errors", []):
            if e not in ERRORS:
                errs.append(f"attempts.jsonl:{i}: неизвестный тип ошибки {e}")
    items = th.load_items()
    for iid, it in items.items():
        if it["subtopic"] not in valid:
            errs.append(f"theory.toml: {iid} — неизвестная подтема {it['subtopic']}")
    for i, a in enumerate(attempts, 1):
        for t in a.get("theory", []):
            if t not in items:
                errs.append(f"attempts.jsonl:{i}: нет пункта теории {t}")
    for i, e in enumerate(read_jsonl(th.THEORY_LOG), 1):
        if e.get("item") not in items:
            errs.append(f"theory.jsonl:{i}: нет пункта теории {e.get('item')}")
        if e.get("action") not in th.ACTIONS:
            errs.append(f"theory.jsonl:{i}: неизвестное действие {e.get('action')}")
    if errs:
        raise SystemExit("ошибки валидации:\n  " + "\n  ".join(errs))


# ---------------------------------------------------------------- CLI

def current_session(sessions: list[dict]) -> dict | None:
    if sessions and not sessions[-1].get("ended"):
        return sessions[-1]
    return None


def rewrite_sessions(sessions: list[dict]) -> None:
    SESSIONS.write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in sessions), encoding="utf-8")


def cmd_show(a):
    problems = load_problems()
    p = problems.get(a.id)
    if not p:
        raise SystemExit(f"нет задачи {a.id}")
    print(f"# {p.id}  [{', '.join(p.subtopics) or 'без разметки'}]  сложность {p.difficulty or '?'}")
    print(f"файл: {p.path.relative_to(ROOT)}\n")
    print(p.sections.get("Условие", ""))
    if a.full:
        for k, v in p.sections.items():
            if k != "Условие":
                print(f"\n## {k}\n{v}")
        if p.meta.get("key_idea"):
            print(f"\nКлючевая идея: {p.meta['key_idea']}")


def cmd_pick(a):
    problems = load_problems()
    attempts = read_jsonl(ATTEMPTS)
    for p, why in pick(problems, attempts, a.minutes, a.mode, a.topic, a.seed):
        print(f"{p.id}\t{','.join(p.subtopics)}\tсл.{p.difficulty}\t{why}")


def cmd_session_start(a):
    sessions = read_jsonl(SESSIONS)
    if current_session(sessions):
        raise SystemExit(f"сессия {sessions[-1]['id']} уже открыта — сначала session-end")
    today = date.today().isoformat()
    n = sum(1 for s in sessions if s["id"].startswith(today)) + 1
    s = {"id": f"{today}-{n}", "mode": a.mode, "started": now_iso(), "minutes": a.minutes, "note": a.note or ""}
    append_jsonl(SESSIONS, s)
    print(s["id"])


def cmd_log(a):
    problems = load_problems()
    if a.id not in problems:
        raise SystemExit(f"нет задачи {a.id}")
    if a.result not in RESULTS:
        raise SystemExit(f"result: одно из {', '.join(RESULTS)}")
    errors = [e for e in (a.errors or "").split(",") if e]
    bad = [e for e in errors if e not in ERRORS]
    if bad:
        raise SystemExit(f"неизвестные ошибки {bad}; допустимо: {', '.join(ERRORS)}")
    theory_ids = [t for t in (a.theory or "").split(",") if t]
    items = th.load_items()
    bad = [t for t in theory_ids if t not in items]
    if bad:
        raise SystemExit(f"нет пунктов теории {bad}; смотри: shad.py theory --sub <подтема>")
    sess = current_session(read_jsonl(SESSIONS))
    rec = {
        "ts": a.ts or now_iso(),
        "session": sess["id"] if sess else None,
        "problem": a.id,
        "result": a.result,
        "hints": a.hints,
        "minutes": a.minutes,
        "confidence": a.conf,
        "errors": errors,
        "note": a.note or "",
    }
    if theory_ids:
        rec["theory"] = theory_ids
    append_jsonl(ATTEMPTS, rec)
    # пробел в теории, вскрытый задачей
    if theory_ids and (a.result != "solved" or "fact" in errors):
        for t in theory_ids:
            append_jsonl(th.THEORY_LOG, {"ts": rec["ts"], "item": t, "action": "gap", "result": None, "minutes": None,
                                         "source": None, "confidence": None, "problem": a.id, "note": a.note or ""})
    print(json.dumps(rec, ensure_ascii=False))


def cmd_session_end(a):
    sessions = read_jsonl(SESSIONS)
    s = current_session(sessions)
    if not s:
        raise SystemExit("нет открытой сессии")
    s["ended"] = now_iso()
    if a.note:
        s["note"] = (s.get("note", "") + " " + a.note).strip()
    rewrite_sessions(sessions)
    att = [x for x in read_jsonl(ATTEMPTS) if x.get("session") == s["id"]]
    print(f"сессия {s['id']} закрыта: задач {len(att)}, " +
          ", ".join(f"{k} {sum(1 for x in att if x['result'] == k)}" for k in RESULTS if any(x['result'] == k for x in att)))


def cmd_stats(a):
    problems = load_problems()
    attempts = read_jsonl(ATTEMPTS)
    topics = load_topics()
    m = mastery(problems, attempts)
    states = problem_states(problems, attempts)
    print(f"Попыток: {len(attempts)}, задач тронуто: {len(states)}/{len(problems)}")
    if not m:
        print("Пока нет данных — начни с диагностики: shad.py pick --mode diagnostic")
        return
    print("\nПодтемы (от слабых к сильным):")
    for st, v in sorted(m.items(), key=lambda kv: kv[1]["mastery"]):
        t, s = st.split(".")
        name = topics.get(t, {}).get("sub", {}).get(s, st)
        errs = ", ".join(f"{ERRORS[e]}×{n}" for e, n in sorted(v["errors"].items(), key=lambda x: -x[1]))
        print(f"  {v['mastery']:.2f}  {LEVEL_RU[v['level']]:<12} {st:<30} {name}  [{v['attempts']} поп.]{'  ' + errs if errs else ''}")
    cmd_due(a)


def cmd_due(a):
    problems = load_problems()
    states = problem_states(problems, read_jsonl(ATTEMPTS))
    due = sorted(((pid, s) for pid, s in states.items() if s["due"]), key=lambda kv: kv[1]["due"])
    print(f"\nПовторения ({len(due)}):")
    for pid, s in due:
        mark = "СЕГОДНЯ" if s["overdue_days"] >= 0 else f"через {-s['overdue_days']} дн."
        print(f"  {s['due']}  {mark:<14} {pid}  (последний результат: {RESULTS[s['last_result']][1]})")


def cmd_theory(a):
    items = th.load_items()
    if not items:
        raise SystemExit("нет theory.toml")
    st = th.states(items, read_jsonl(th.THEORY_LOG))
    topics = load_topics()
    cov = th.coverage(items, st)
    cur = None
    for iid, it in items.items():
        if a.sub and not iid.startswith(a.sub):
            continue
        if a.status and st[iid]["status"] != a.status:
            continue
        if it["subtopic"] != cur:
            cur = it["subtopic"]
            t, s_ = cur.split(".")
            c = cov[cur]
            print(f"\n## {topics[t]['sub'][s_]}  ({cur})  разобрано {c['studied']}/{c['total']}, знаю {c['known']}" +
                  (f", пробелов {c['gaps']}" if c["gaps"] else ""))
        s = st[iid]
        due = f"  повтор {s['due']}" if s["due"] and s["status"] != "gap" else ""
        print(f"  [{th.STATUS_RU[s['status']]:<20}] {iid:<42} {it['name']}{'' if it['program'] else '  (вне программы)'}{due}")


def cmd_theory_log(a):
    items = th.load_items()
    if a.item not in items:
        cand = [i for i in items if a.item in i]
        raise SystemExit(f"нет пункта {a.item}" + (f"; может быть: {', '.join(cand[:8])}" if cand else ""))
    if a.action == "quiz" and a.result not in th.QUIZ_RESULTS:
        raise SystemExit("для quiz нужен --result ok|shaky|forgot")
    rec = {"ts": a.ts or now_iso(), "item": a.item, "action": a.action, "result": a.result if a.action == "quiz" else None,
           "minutes": a.minutes, "source": a.source, "confidence": a.conf, "problem": a.problem, "note": a.note or ""}
    append_jsonl(th.THEORY_LOG, rec)
    st = th.states(items, read_jsonl(th.THEORY_LOG))[a.item]
    print(f"{a.item}: {th.STATUS_RU[st['status']]}" + (f", следующая проверка {st['due']}" if st["due"] else ""))


def cmd_theory_due(a):
    items = th.load_items()
    st = th.states(items, read_jsonl(th.THEORY_LOG))
    due = sorted(((i, s) for i, s in st.items() if s["due"] and s["overdue_days"] >= 0),
                 key=lambda kv: (kv[1]["status"] != "gap", kv[1]["due"]))
    print(f"Теория к разбору/повтору ({len(due)}):")
    for iid, s in due:
        why = "пробел из задач " + ", ".join(s["problems"]) if s["status"] == "gap" else f"повтор с {s['due']}"
        print(f"  {iid:<42} {items[iid]['name']}  — {why}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="shad")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build").set_defaults(fn=build)
    p = sub.add_parser("show"); p.add_argument("id"); p.add_argument("--full", action="store_true"); p.set_defaults(fn=cmd_show)
    p = sub.add_parser("pick"); p.add_argument("--minutes", type=int, default=90); p.add_argument("--mode", choices=MODES, default="practice")
    p.add_argument("--topic"); p.add_argument("--seed", type=int); p.set_defaults(fn=cmd_pick)
    p = sub.add_parser("session-start"); p.add_argument("--mode", choices=MODES, default="practice"); p.add_argument("--minutes", type=int)
    p.add_argument("--note"); p.set_defaults(fn=cmd_session_start)
    p = sub.add_parser("log"); p.add_argument("id"); p.add_argument("result", choices=list(RESULTS))
    p.add_argument("--minutes", type=float, required=True); p.add_argument("--hints", type=int, default=0)
    p.add_argument("--conf", type=int, choices=range(1, 6)); p.add_argument("--errors"); p.add_argument("--note")
    p.add_argument("--theory", help="пункты теории через запятую, которых не хватило (станут «пробелом»)")
    p.add_argument("--ts", help="ISO-время, если попытка была раньше"); p.set_defaults(fn=cmd_log)
    p = sub.add_parser("session-end"); p.add_argument("--note"); p.set_defaults(fn=cmd_session_end)
    sub.add_parser("stats").set_defaults(fn=cmd_stats)
    sub.add_parser("due").set_defaults(fn=cmd_due)
    p = sub.add_parser("theory", help="список теории со статусами"); p.add_argument("--sub", help="префикс: linalg или linalg.eigen")
    p.add_argument("--status", choices=list(th.STATUS_RU)); p.set_defaults(fn=cmd_theory)
    p = sub.add_parser("theory-log", help="записать разбор/блиц/пробел по пункту теории")
    p.add_argument("item"); p.add_argument("action", choices=th.ACTIONS); p.add_argument("--result", choices=list(th.QUIZ_RESULTS))
    p.add_argument("--minutes", type=float); p.add_argument("--source", help="книга/глава/конспект")
    p.add_argument("--conf", type=int, choices=range(1, 6)); p.add_argument("--problem"); p.add_argument("--note")
    p.add_argument("--ts"); p.set_defaults(fn=cmd_theory_log)
    sub.add_parser("theory-due", help="что разобрать/повторить из теории").set_defaults(fn=cmd_theory_due)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
