#!/usr/bin/env python3
"""Импорт задач из raw/supershad/source в problems/<exam>/<n>.md.

Формат файла задачи: TOML-фронтматтер между строками `+++`, затем markdown
с LaTeX-формулами ($...$, $$...$$), который рендерится KaTeX.

Повторный запуск не трогает поля разметки (topics, subtopics, difficulty,
key_idea), если файл уже существует — обновляются только тексты.
"""
from __future__ import annotations

import re
import shutil
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "raw" / "supershad" / "source"
DST = ROOT / "problems"

BRANCHES = {"minsk": "minsk", "nsk": "novosibirsk", "kharkiv": "kharkiv"}


def exam_id(folder: str) -> tuple[str, str]:
    """'25-05-2019' -> ('2019-05-25', 'moscow'); '07-04-2013-nsk' -> ('2013-04-07-nsk', 'novosibirsk')."""
    parts = folder.split("-")
    d, m, y = parts[:3]
    suffix = parts[3] if len(parts) > 3 else ""
    eid = f"{y}-{m}-{d}" + (f"-{suffix}" if suffix else "")
    return eid, BRANCHES.get(suffix, "moscow")


def tex_body(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    m = re.search(r"\\begin\{document\}(.*)\\end\{document\}", text, re.S)
    if not m:
        raise ValueError(f"no document body in {path}")
    return m.group(1).strip()


def clean_listing(code: str) -> str:
    code = re.sub(r"\\textbf\{([^{}]*)\}", r"\1", code)
    return code.replace("+", "").replace("\\_", "_")


def tabular_to_md(m: re.Match) -> str:
    rows = [r.strip() for r in re.split(r"\\\\", m.group(2).replace("\\hline", ""))]
    rows = [[c.strip() for c in r.split("&")] for r in rows if r]
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    out = ["| " + " | ".join(rows[0]) + " |", "|" + ":-:|" * width]
    out += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n\n" + "\n".join(out) + "\n\n"


def env_list(body: str, env: str, marker: str) -> str:
    def repl(m: re.Match) -> str:
        items = re.split(r"\\item\s*", m.group(1))[1:]
        out = []
        for i, it in enumerate(items, 1):
            prefix = f"{i}." if marker == "1." else "-"
            out.append(f"{prefix} {it.strip()}")
        return "\n\n" + "\n".join(out) + "\n\n"

    return re.sub(rf"\\begin\{{{env}\}}(?:\[[^\]]*\])?(.*?)\\end\{{{env}\}}", repl, body, flags=re.S)


def tex_to_md(body: str, asset_prefix: str) -> str:
    s = body
    # Код
    s = re.sub(
        r"\\begin\{lstlisting\}(?:\[[^\]]*\])?\n?(.*?)\\end\{lstlisting\}",
        lambda m: "\n```text\n" + clean_listing(m.group(1)).rstrip() + "\n```\n",
        s,
        flags=re.S,
    )
    s = re.sub(r"\\lstinline(.)(.*?)\1", lambda m: f"`{m.group(2)}`", s)
    s = re.sub(r"\\lstinputlisting(?:\[[^\]]*\])?\{([^}]*)\}", lambda m: f"\n[листинг: {m.group(1)}]({asset_prefix}{m.group(1)})\n", s)
    # Картинки
    s = re.sub(
        r"\\begin\{figure\}(?:\[[^\]]*\])?\s*\\center\{\\includegraphics(?:\[[^\]]*\])?\{([^}]*)\}\}\s*\\end\{figure\}",
        lambda m: f"\n\n![]({asset_prefix}{m.group(1)}.png)\n\n",
        s,
        flags=re.S,
    )
    s = re.sub(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]*)\}", lambda m: f"![]({asset_prefix}{m.group(1)}.png)", s)
    # Таблицы
    s = re.sub(r"\\begin\{table\}(?:\[[^\]]*\])?\s*(.*?)\s*\\end\{table\}", r"\1", s, flags=re.S)
    s = re.sub(r"\\begin\{tabular\}\{([^}]*)\}(.*?)\\end\{tabular\}", tabular_to_md, s, flags=re.S)
    # Списки
    s = env_list(s, "enumerate", "1.")
    s = env_list(s, "itemize", "-")
    # Текстовые команды
    s = re.sub(r"\\paragraph\{([^}]*)\}", r"\n\n**\1** ", s)
    s = re.sub(r"\\textbf\{([^{}]*)\}", r"**\1**", s)
    s = re.sub(r"\\(?:textit|emph)\{([^{}]*)\}", r"*\1*", s)
    s = s.replace("<<", "«").replace(">>", "»").replace("---", "—")
    s = s.replace("~", "\u00a0")
    # Перенос строки `\\` вне формул -> абзац. Внутри $...$ / окружений не трогаем.
    s = split_outside_math(s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


MATH_RE = re.compile(
    r"(\$\$.*?\$\$|\$.*?\$|\\\[.*?\\\]|\\begin\{(align\*?|array|cases|pmatrix|matrix|vmatrix|rcases|tabular)\}.*?\\end\{\2\}|```.*?```)",
    re.S,
)


def split_outside_math(s: str) -> str:
    out, pos = [], 0
    for m in MATH_RE.finditer(s):
        out.append(re.sub(r"\\\\\s*", "\n\n", s[pos : m.start()]))
        chunk = m.group(0)
        # align*/cases вне $$ — оборачиваем в $$, чтобы KaTeX их отрисовал
        if chunk.startswith("\\begin{") and not chunk.startswith("\\begin{tabular"):
            chunk = f"\n$$\n{chunk}\n$$\n"
        out.append(chunk)
        pos = m.end()
    out.append(re.sub(r"\\\\\s*", "\n\n", s[pos:]))
    return "".join(out)


def mjax_answer(path: Path) -> str:
    html = path.read_text(encoding="utf-8").strip()
    html = re.sub(r'<script type="math/tex; mode=display">(.*?)</script>', r"$$\1$$", html, flags=re.S)
    html = re.sub(r'<script type="math/tex">(.*?)</script>', r"$\1$", html, flags=re.S)
    html = re.sub(r"<br\s*/?>", "\n", html)
    html = re.sub(r"<[^>]+>", "", html)
    return html.replace("&laquo;", "«").replace("&raquo;", "»").replace("&nbsp;", "\u00a0").strip()


def toml_str(v: str) -> str:
    return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'


def toml_val(v) -> str:
    if v is None:
        return '""'
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, list):
        return "[" + ", ".join(toml_str(x) for x in v) + "]"
    return toml_str(str(v))


def read_existing_meta(path: Path) -> dict:
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    m = re.match(r"\+\+\+\n(.*?)\n\+\+\+\n", text, re.S)
    return tomllib.loads(m.group(1)) if m else {}


def main() -> int:
    if not SRC.exists():
        print(f"нет {SRC}", file=sys.stderr)
        return 1
    count = 0
    for exam_dir in sorted(SRC.iterdir()):
        if not exam_dir.is_dir():
            continue
        eid, branch = exam_id(exam_dir.name)
        out_dir = DST / eid
        out_dir.mkdir(parents=True, exist_ok=True)
        for pdir in sorted(exam_dir.iterdir(), key=lambda p: int(p.name) if p.name.isdigit() else 999):
            if not (pdir / "problem.tex").exists():
                continue
            n = int(pdir.name)
            asset_prefix = f"assets/{n}-"
            for extra in pdir.iterdir():
                if extra.suffix in (".png", ".cpp"):
                    (out_dir / "assets").mkdir(exist_ok=True)
                    shutil.copy(extra, out_dir / "assets" / f"{n}-{extra.name}")

            statement = tex_to_md(tex_body(pdir / "problem.tex"), asset_prefix)
            solutions = [
                tex_to_md(tex_body(p), asset_prefix)
                for p in sorted(pdir.glob("solution *.tex"))
            ]
            answer = mjax_answer(pdir / "answer.mjax") if (pdir / "answer.mjax").exists() else ""

            out = out_dir / f"{n}.md"
            old = read_existing_meta(out)
            meta = {
                "id": f"{eid}-{n}",
                "source": "supershad",
                "exam": eid,
                "branch": branch,
                "year": int(eid[:4]),
                "number": n,
                "topics": old.get("topics", []),
                "subtopics": old.get("subtopics", []),
                "difficulty": old.get("difficulty", 0),
                "key_idea": old.get("key_idea", ""),
                "has_answer": bool(answer),
                "has_solution": bool(solutions),
                "url": f"https://efiminem.github.io/supershad/{exam_dir.name}/",
            }
            # всё, что добавлено вручную (duplicate_of, variants, related, ...), сохраняем
            for k, v in old.items():
                meta.setdefault(k, v)
            lines = ["+++"] + [f"{k} = {toml_val(v)}" for k, v in meta.items()] + ["+++", ""]
            lines += ["## Условие", "", statement, ""]
            if answer:
                lines += ["## Ответ", "", answer, ""]
            for i, sol in enumerate(solutions, 1):
                lines += [f"## Решение{'' if len(solutions) == 1 else f' {i}'}", "", sol, ""]
            out.write_text("\n".join(lines), encoding="utf-8")
            count += 1
    print(f"импортировано задач: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
