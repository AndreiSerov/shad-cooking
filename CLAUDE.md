# shad-cooking — подготовка к вступительным в ШАД

Личный трекер: банк задач, журнал попыток, модель «что знаю / что повторить», дашборд.

## Данные (источник правды — текстовые файлы в git)
- `problems/<exam>/<n>.md`: задачи архива 2012–2019 (`source = "supershad"`, импорт из github.com/efiminem/supershad, MIT) и официальные разборы 2022–2025 (`source = "shad-official"`, перенесены из PDF в `raw/official`, поля `stage` и `track`). Сверху TOML-фронтматтер между `+++`: `topics`, `subtopics`, `difficulty` (1–3), `key_idea`, `duplicate_of`. Ниже разделы `## Условие`, `## Ответ`, `## Решение`.
- `problems/extra/...`: дополнительные задачи (`source = "generated"` или название сборника).
- `links.txt`: связи между задачами (`VARIANT` — тот же метод с другими данными, `RELATED` — общая идея). Подбор после провала предлагает связанные задачи. Дубли помечаются полем `duplicate_of` во фронтматтере. Проверка на дубли: `python3 tools/dedup.py` (текстовая); ложные пары — в `not_duplicates.txt`.
- `topics.toml`: таксономия. Ключи подтем `тема.подтема` нельзя переименовывать, на них ссылается журнал.
- `attempts.jsonl`, `sessions.jsonl`: журнал. Пишем **только** через `tools/shad.py log` / `session-start` / `session-end`, руками не правим.
- `config.toml`: дата экзамена.
- `sources.md`: каталог источников задач после 2019 года.
- `theory.toml`: пункты теории по подтемам (по официальной программе ШАД 2026 + стандартные приёмы), id `тема.подтема.ключ`. `theory.jsonl`: журнал разбора, блица и пробелов, пишем только через `shad.py theory-log` / `log --theory`.
- `notes/<тема>.md`: шпаргалки фактов, которых не хватило при решении.

Производные, не редактировать: `shad.db` (SQLite, в .gitignore), `docs/data.js`, `docs/problems/*/assets`.

## Команды
- `python3 tools/shad.py build`: пересобрать БД и данные дашборда (`make build`).
- `show <id> [--full]`, `pick`, `log`, `stats`, `due`, `session-start`, `session-end`, `theory`, `theory-log`, `theory-due`: см. `tools/shad.py --help`.
- Дашборд: приватный артефакт claude.ai (`artifact_url` в `config.toml`), после каждого `build` в конце сессии обновляем в нём `data.js`. Локально: `make serve` → http://localhost:8000. `make publish`: коммит и пуш на GitHub Pages: https://andreiserov.github.io/shad-cooking/ (репозиторий публичный, AndreiSerov/shad-cooking, Pages из `main:/docs`).
- Ad-hoc запросы: `sqlite3 shad.db`. Таблицы `problems`, `problem_subtopics`, `problem_links`, `attempts`, `attempt_errors`, `mastery`, `problem_state`, `theory_items`, `theory_log`, `theory_state`, view `v_attempts`.

## Сессии
Решение задач, проверку, подсказки и запись попыток веди по скиллу `shad-session` (`.claude/skills/shad-session/SKILL.md`).

## Правила
- Только stdlib Python, без зависимостей.
- Чужие защищённые задачники (ШАДХелпер и др.) не копируем в репозиторий целиком: в `sources.md` хранятся только ссылки. Отдельные задачи из сборников брать можно, с указанием источника и номера (`source`, `number`, `url`). Репозиторий может быть публичным на GitHub Pages.
- Переимпорт архива (`tools/import_supershad.py`) сохраняет ручную разметку.
