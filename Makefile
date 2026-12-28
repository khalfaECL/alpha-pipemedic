.PHONY: lint typecheck test eval cockpit tf-init tf-plan tf-apply destroy

lint:
	uv run ruff check src chaos ui tests

typecheck:
	uv run mypy

test:
	uv run pytest -v

eval:
	uv run pipemedic eval --fail-on-gate

cockpit:
	uv run pipemedic cockpit

tf-init:
	terraform -chdir=infra/terraform init

tf-plan:
	terraform -chdir=infra/terraform plan

tf-apply:
	terraform -chdir=infra/terraform apply

destroy:
	terraform -chdir=infra/terraform destroy
