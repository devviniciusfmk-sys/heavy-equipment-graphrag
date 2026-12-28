.PHONY: demo test lint eval report

demo:
	@echo "Block 0 skeleton: the demo arrives with blocks B and C."

test:
	uv run pytest

lint:
	uv run ruff check .
	uv run mypy

eval:
	@echo "Block 0 skeleton: evals arrive with block D."

report:
	@echo "Block 0 skeleton: the report arrives with block D."
