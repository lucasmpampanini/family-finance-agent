.PHONY: install run test lint

install:
	python -m pip install -e .[dev]

run:
	python -m family_finance_agent.main

test:
	pytest -q

lint:
	ruff check src tests
