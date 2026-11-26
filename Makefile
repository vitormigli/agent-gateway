.PHONY: run test lint eval eval-canary up down release canary promote rollback status

run:
	MOCK_LLM=$${MOCK_LLM:-1} uv run uvicorn agent_gateway.api:app --reload --port 8000

test:
	uv run pytest

lint:
	uv run ruff check .

eval:
	uv run python evals/run_eval.py

eval-canary:   # needs a running stack: make up && ./scripts/deploy.sh release v2
	uv run python evals/canary_eval.py

up:
	./scripts/deploy.sh up

down:
	./scripts/deploy.sh down

release:       # make release V=v2
	./scripts/deploy.sh release $(V)

canary:        # make canary PCT=10
	./scripts/deploy.sh canary $(PCT)

promote:
	./scripts/deploy.sh promote

rollback:
	./scripts/deploy.sh rollback

status:
	./scripts/deploy.sh status
