SHELL := /bin/bash
TF_DIR := terraform
ENVS := management security workloads-dev
LOCALSTACK_URL := http://localhost:4566

.PHONY: up down fmt validate plan apply test lint clean

up:
	docker compose up -d --wait
	@echo "Waiting for LocalStack health endpoint..."
	@for i in $$(seq 1 30); do \
		if curl -fsS "$(LOCALSTACK_URL)/_localstack/health" >/dev/null 2>&1; then \
			echo "LocalStack is ready."; \
			exit 0; \
		fi; \
		sleep 2; \
	done; \
	echo "LocalStack did not become ready in time." >&2; exit 1

down:
	docker compose down -v --remove-orphans

fmt:
	terraform -chdir=$(TF_DIR) fmt -check -recursive

validate:
	@for env in $(ENVS); do \
		echo "==> Validating $$env"; \
		terraform -chdir=$(TF_DIR)/environments/$$env init -backend=false -input=false >/dev/null && \
		terraform -chdir=$(TF_DIR)/environments/$$env validate; \
	done

plan:
	@for env in $(ENVS); do \
		echo "==> Planning $$env"; \
		terraform -chdir=$(TF_DIR)/environments/$$env init -input=false >/dev/null && \
		terraform -chdir=$(TF_DIR)/environments/$$env plan -input=false; \
	done

apply:
	@for env in $(ENVS); do \
		echo "==> Applying $$env"; \
		terraform -chdir=$(TF_DIR)/environments/$$env init -input=false >/dev/null && \
		terraform -chdir=$(TF_DIR)/environments/$$env apply -auto-approve -input=false; \
	done

test:
	pytest -v tests/

lint: fmt validate
	@if command -v trivy >/dev/null 2>&1; then \
		trivy config --severity HIGH,CRITICAL --exit-code 1 $(TF_DIR); \
	else \
		echo "trivy not installed; skipping security scan."; \
	fi

clean:
	@for env in $(ENVS); do \
		rm -rf $(TF_DIR)/environments/$$env/.terraform $(TF_DIR)/environments/$$env/terraform.tfstate*; \
	done
