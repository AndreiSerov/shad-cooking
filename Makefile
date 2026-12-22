PY := python3
.PHONY: build stats due import serve publish
build:            ## пересобрать shad.db и docs/data.js
	$(PY) tools/shad.py build
stats: build      ## сводка по темам в терминале
	$(PY) tools/shad.py stats
due:
	$(PY) tools/shad.py due
import:           ## переимпорт архива supershad (разметка сохраняется)
	test -d raw/supershad || git clone --depth 1 https://github.com/efiminem/supershad raw/supershad
	$(PY) tools/import_supershad.py && $(PY) tools/shad.py build
serve: build      ## дашборд на http://localhost:8000
	cd docs && $(PY) -m http.server 8000
publish: build    ## закоммитить данные и запушить (GitHub Pages из /docs)
	git add -A && git commit -m "progress $$(date +%F)" && git push
