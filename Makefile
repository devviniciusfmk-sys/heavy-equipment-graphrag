.PHONY: demo site site-data test lint eval report

demo:
	bash scripts/demo.sh

# Site and POST /v1/ask over the in-memory corpus, on http://127.0.0.1:8000
site:
	uv run --frozen uvicorn webdemo.server:app --host 127.0.0.1 --port 8000 --no-access-log

# Rebuild the recorded answers and the evaluation data the page shows.
site-data:
	uv run --frozen python -m webdemo.record
	uv run --frozen python -m webdemo.evaluation

test:
	uv run --frozen pytest --strict-markers tests evals/test_grading.py

lint:
	uv run --frozen ruff check .
	uv run --frozen mypy

eval:
	bash scripts/dev_eval.sh

report:
	uv run --offline --frozen python -m scripts.dev_report
