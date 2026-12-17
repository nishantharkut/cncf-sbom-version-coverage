PYTHON ?= python3

.PHONY: test fetch study analyze

test:
	$(PYTHON) -m pytest -q tests

fetch:            ## list the bucket and download the newest SBOM per project (about 775 MB)
	$(PYTHON) src/list_keys.py cncf-project-sboms > data/keys-project.json
	$(PYTHON) src/fetch.py
	$(PYTHON) src/parse.py

study:            ## network lookups, cached under data/
	$(PYTHON) src/gomajor.py
	$(PYTHON) src/depsdev_batch.py

analyze:          ## offline, from the committed CSV and JSONL files
	$(PYTHON) src/analyze.py > data/analysis.txt
	$(PYTHON) src/eol.py data > data/eol-analysis.txt
