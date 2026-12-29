.PHONY: demo test lint eval report

demo:
	bash scripts/demo.sh

test:
	uv run --frozen pytest --strict-markers tests evals/test_grading.py evals/test_text_baseline.py

lint:
	uv run --frozen ruff check .
	uv run --frozen mypy

eval:
	bash scripts/dev_eval.sh

report:
	uv run --offline --frozen python -m scripts.dev_report
