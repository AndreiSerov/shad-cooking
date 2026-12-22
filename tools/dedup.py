#!/usr/bin/env python3
"""Поиск дублей и почти-дублей среди условий задач.

Сравнивает нормализованные условия по двум признакам:
  text  — Жаккар по 4-граммам слов текста (без формул);
  math  — Жаккар по токенам формул (команды, буквы, числа).
Итоговое сходство — максимум из полного (текст+формулы) и взвешенного.

  python3 tools/dedup.py [--min 0.5] [--new-only SOURCE]

Пары, уже связанные полем duplicate_of, помечаются «уже отмечено».
Пары, признанные разными задачами, можно занести в not_duplicates.txt
(по строке «id1 id2»), чтобы они больше не всплывали.
"""
from __future__ import annotations

import argparse
import re
import sys
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import shad  # noqa: E402

IGNORE = shad.ROOT / "not_duplicates.txt"
MATH_RE = re.compile(r"\$\$.*?\$\$|\$.*?\$", re.S)


def split(statement: str) -> tuple[str, str]:
    maths = " ".join(MATH_RE.findall(statement))
    text = MATH_RE.sub(" ", statement)
    return text, maths


def words(s: str) -> list[str]:
    s = s.lower().replace("ё", "е")
    return re.findall(r"[a-zа-я0-9]+", s)


def shingles(ws: list[str], k: int) -> set:
    if len(ws) < k:
        return {tuple(ws)} if ws else set()
    return {tuple(ws[i : i + k]) for i in range(len(ws) - k + 1)}


def math_tokens(s: str) -> set:
    toks = re.findall(r"\\[a-zA-Z]+|[a-zA-Z]|\d+|[=<>+\-*/^_]", s)
    return {tuple(toks[i : i + 3]) for i in range(max(1, len(toks) - 2))} if toks else set()


def jacc(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=float, default=0.5)
    ap.add_argument("--new-only", help="сравнивать только задачи этого source со всеми остальными")
    a = ap.parse_args()

    probs = shad.load_problems()
    ignore = set()
    if IGNORE.exists():
        for line in IGNORE.read_text().splitlines():
            parts = line.split("#")[0].split()
            if len(parts) == 2:
                ignore.add(frozenset(parts))

    feats = {}
    for p in probs.values():
        text, maths = split(p.sections.get("Условие", ""))
        tw = words(text)
        feats[p.id] = (shingles(tw, 4), shingles(tw, 1), math_tokens(maths), shingles(words(text + " " + maths), 3))

    out = []
    for x, y in combinations(probs, 2):
        if a.new_only and a.new_only not in (probs[x].meta.get("source"), probs[y].meta.get("source")):
            continue
        if frozenset((x, y)) in ignore:
            continue
        fx, fy = feats[x], feats[y]
        full = jacc(fx[3], fy[3])
        # короткие шаблонные формулировки («Вычислите интеграл») не считаем совпадением по тексту
        t4 = jacc(fx[0], fy[0]) if min(len(fx[0]), len(fy[0])) >= 6 else 0.0
        vocab_ok = min(len(fx[1]), len(fy[1])) >= 8
        vocab = jacc(fx[1], fy[1]) if vocab_ok else 0.0
        m = jacc(fx[2], fy[2])
        # перефразировка: общий словарь + одинаковые формулы
        para = 0.5 * vocab + 0.5 * m if fx[2] and fy[2] else vocab * 0.8
        score = max(full, t4, para * 0.9)
        if score >= a.min:
            out.append((score, x, y, full, t4, vocab, m))

    out.sort(reverse=True)
    for score, x, y, full, t4, vocab, m in out:
        dup = probs[x].meta.get("duplicate_of") == y or probs[y].meta.get("duplicate_of") == x
        print(f"{score:.2f}  {x:<22} {y:<22} full={full:.2f} text4={t4:.2f} vocab={vocab:.2f} math={m:.2f}{'  [уже отмечено]' if dup else ''}")
    print(f"\nпар выше порога {a.min}: {len(out)}", file=sys.stderr)


if __name__ == "__main__":
    main()
