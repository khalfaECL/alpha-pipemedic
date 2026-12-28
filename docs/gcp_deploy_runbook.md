# PipeMedic — GCP Terraform Deploy & Teardown Runbook

> **Cost Guardrail:** Keep GCP billing **OFF** during local development (`DuckDB` costs `$0.00`). Only enable billing briefly for a live cloud demonstration, then execute **`make destroy`** immediately after recording.

## Prerequisites (Windows)
1. Install **Terraform CLI** (`>= 1.7`):
   ```powershell
   winget install Hashicorp.Terraform
   ```
2. Install **Google Cloud SDK (`gcloud`)** and authenticate:
   ```powershell
   winget install Google.CloudSDK
   gcloud auth login
   gcloud auth application-default login
   gcloud config set project <YOUR_GCP_PROJECT_ID>
   ```
3. **Docker Desktop** running (already installed if building locally; otherwise use Cloud Build).
4. Reopen your terminal so `terraform` and `gcloud` are on `PATH`.

## 1. Validate Terraform Locally (Free — No Billing Needed)
```powershell
terraform -chdir=infra/terraform init -backend=false
terraform -chdir=infra/terraform fmt -check -recursive
terraform -chdir=infra/terraform validate
```

## 2. Configure Variables
Copy `infra/terraform/terraform.tfvars.example` to `infra/terraform/terraform.tfvars` (gitignored!) and fill in your real project ID and image URI:
```hcl
project_id      = "<YOUR_GCP_PROJECT_ID>"
region          = "europe-west1"
bq_location     = "EU"
container_image = "europe-west1-docker.pkg.dev/<YOUR_GCP_PROJECT_ID>/pipemedic/cockpit:v0.1.0"
```

## 3. Build & Push Container (Only When Ready With Billing ON)
```powershell
gcloud services enable artifactregistry.googleapis.com
gcloud artifacts repositories create pipemedic --repository-format=docker --location=europe-west1
gcloud auth configure-docker europe-west1-docker.pkg.dev
docker build -t europe-west1-docker.pkg.dev/<YOUR_GCP_PROJECT_ID>/pipemedic/cockpit:v0.1.0 .
docker push europe-west1-docker.pkg.dev/<YOUR_GCP_PROJECT_ID>/pipemedic/cockpit:v0.1.0
```

## 4. Deploy Infrastructure (`make tf-init` → `make tf-plan` → `make tf-apply`)
```powershell
terraform -chdir=infra/terraform init
terraform -chdir=infra/terraform plan
terraform -chdir=infra/terraform apply
```
Resources created (least-privilege EU residency):
- **3 BigQuery datasets:** `pipemedic_raw`, `pipemedic_staging`, `pipemedic_mart` (`EU`)
- **Pub/Sub:** `pipemedic-incidents` + `pipemedic-incidents-sub` + dead-letter topic
- **Secret Manager:** `pipemedic-llm-api-key` container (populate secret version outside TF state!)
- **3 separated IAM service accounts:**
  - `pipemedic-readonly` — `dataViewer` on `raw` only (zero writes)
  - `pipemedic-sandbox` — `dataEditor` on `staging` only (zero prod `mart` access)
  - `pipemedic-runner` — Cloud Run runtime (`secretAccessor` + `pubsub.subscriber`)
- **Cloud Run v2 service:** `pipemedic-cockpit` (`min_instance_count = 0` scale-to-zero)

Populate the API key secret version *outside* Terraform state:
```powershell
echo -n "<YOUR_API_KEY>" | gcloud secrets versions add pipemedic-llm-api-key --data-file=-
```

## 5. Smoke Test & Record Demo
- Read URL from `terraform -chdir=infra/terraform output -raw cloud_run_url`.
- Hit `<CLOUD_RUN_URL>/api/health` and follow [docs/demo_script.md](demo_script.md).

## 6. Clean Teardown (Mandatory After Demo)
```powershell
terraform -chdir=infra/terraform destroy
```
Verify in the GCP Console that Cloud Run, BigQuery datasets, Pub/Sub topics, and Secret Manager secret are removed, then turn billing **OFF** again if not needed.
