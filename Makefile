.PHONY: up down test smoke benchmark
up:
	docker compose up --build -d --wait

down:
	docker compose down

test:
	cd services/trust-core && cargo fmt --all -- --check && cargo clippy --locked --all-targets -- -D warnings && cargo test --locked
	cd services/intelligence && python -m ruff check . && python -m ruff format --check . && python -m pytest
	cd apps/web && npm run format:check && npm run lint && npm run typecheck && npm test && npm run build

smoke:
	docker compose run --rm -v $(CURDIR)/scripts:/checks:ro intelligence python /checks/smoke.py --url http://intelligence:8000

benchmark:
	python benchmark/generate_dataset.py
	python benchmark/evaluate.py
