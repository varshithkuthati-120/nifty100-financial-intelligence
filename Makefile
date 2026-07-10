.PHONY: init load validate test report dashboard api clean

init:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt

load:
	python3 -m src.etl.loader

validate:
	python3 -m src.etl.validator

test:
	python3 -m pytest tests/ -v --tb=short

report: load validate
	@echo "load_audit.csv and validation_failures.csv regenerated in output/"

dashboard:
	@echo "Dashboard is a Sprint 4 deliverable — not yet implemented."

api:
	@echo "API server is a Sprint 6 deliverable — not yet implemented."

clean:
	find . -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete
	rm -rf .pytest_cache
