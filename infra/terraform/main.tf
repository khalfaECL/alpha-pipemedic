# PipeMedic GCP Infrastructure (Sprint 5)
# Enforces ADR-003 least-privilege separation at cloud IAM level:
#   - pipemedic-readonly: viewer on raw dataset ONLY (zero writes)
#   - pipemedic-sandbox:  editor on staging dataset ONLY (zero prod mart access)
#   - pipemedic-runner:   Cloud Run runtime with Secret Manager + Pub/Sub access

locals {
  required_apis = toset([
    "bigquery.googleapis.com",
    "run.googleapis.com",
    "pubsub.googleapis.com",
    "secretmanager.googleapis.com",
    "artifactregistry.googleapis.com",
  ])
}

resource "google_project_service" "apis" {
  for_each           = local.required_apis
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

# --- Isolated Medallion BigQuery Datasets (EU GDPR residency) ---
resource "google_bigquery_dataset" "raw" {
  dataset_id                 = var.raw_dataset_id
  location                   = var.bq_location
  delete_contents_on_destroy = true
  labels                     = var.labels
  depends_on                 = [google_project_service.apis]
}

resource "google_bigquery_dataset" "staging" {
  dataset_id                 = var.staging_dataset_id
  location                   = var.bq_location
  delete_contents_on_destroy = true
  labels                     = var.labels
  depends_on                 = [google_project_service.apis]
}

resource "google_bigquery_dataset" "mart" {
  dataset_id                 = var.mart_dataset_id
  location                   = var.bq_location
  delete_contents_on_destroy = true
  labels                     = var.labels
  depends_on                 = [google_project_service.apis]
}

# --- Incident Event Bus (Pub/Sub + Dead-Letter Topic) ---
resource "google_pubsub_topic" "incidents_dlq" {
  name       = "pipemedic-incidents-dlq"
  labels     = var.labels
  depends_on = [google_project_service.apis]
}

resource "google_pubsub_topic" "incidents" {
  name       = "pipemedic-incidents"
  labels     = var.labels
  depends_on = [google_project_service.apis]
}

resource "google_pubsub_subscription" "incidents_sub" {
  name                 = "pipemedic-incidents-sub"
  topic                = google_pubsub_topic.incidents.id
  ack_deadline_seconds = 60

  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.incidents_dlq.id
    max_delivery_attempts = 5
  }

  labels = var.labels
}

# --- Secret Manager Container (populate secret version outside Terraform state) ---
resource "google_secret_manager_secret" "llm_api_key" {
  secret_id = var.llm_secret_id
  labels    = var.labels

  replication {
    auto {}
  }

  depends_on = [google_project_service.apis]
}

# --- Strictly Separated Least-Privilege Service Accounts (ADR-003) ---
resource "google_service_account" "readonly" {
  account_id   = "pipemedic-readonly"
  display_name = "PipeMedic Read-Only Investigation MCP"
}

resource "google_service_account" "sandbox" {
  account_id   = "pipemedic-sandbox"
  display_name = "PipeMedic Sandbox Verification MCP (staging only)"
}

resource "google_service_account" "runner" {
  account_id   = "pipemedic-runner"
  display_name = "PipeMedic Cloud Run Runtime"
}

# Read-Only SA: query jobs + viewer on raw dataset ONLY.
resource "google_project_iam_member" "readonly_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.readonly.email}"
}

resource "google_bigquery_dataset_iam_member" "readonly_raw_viewer" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.raw.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.readonly.email}"
}

# Sandbox SA: query jobs + viewer on raw + editor on staging ONLY (NEVER prod mart).
resource "google_project_iam_member" "sandbox_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.sandbox.email}"
}

resource "google_bigquery_dataset_iam_member" "sandbox_raw_viewer" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.raw.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.sandbox.email}"
}

resource "google_bigquery_dataset_iam_member" "sandbox_staging_editor" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.staging.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.sandbox.email}"
}

# Cloud Run Runner SA: Secret Manager read + Pub/Sub subscriber.
resource "google_secret_manager_secret_iam_member" "runner_secret_accessor" {
  secret_id = google_secret_manager_secret.llm_api_key.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.runner.email}"
}

resource "google_pubsub_subscription_iam_member" "runner_pubsub_subscriber" {
  subscription = google_pubsub_subscription.incidents_sub.id
  role         = "roles/pubsub.subscriber"
  member       = "serviceAccount:${google_service_account.runner.email}"
}

# --- Cloud Run v2 Service (scale-to-zero for near-zero demo cost) ---
resource "google_cloud_run_v2_service" "cockpit" {
  name                = "pipemedic-cockpit"
  location            = var.region
  deletion_protection = false
  labels              = var.labels

  template {
    service_account = google_service_account.runner.email

    scaling {
      min_instance_count = 0
      max_instance_count = 2
    }

    containers {
      image = var.container_image

      ports {
        container_port = 8080
      }

      env {
        name  = "PIPEMEDIC_ENGINE"
        value = "bigquery"
      }

      env {
        name  = "GCP_PROJECT_ID"
        value = var.project_id
      }

      env {
        name = "PIPEMEDIC_LLM_API_KEY"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.llm_api_key.secret_id
            version = "latest"
          }
        }
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "1Gi"
        }
      }
    }
  }

  depends_on = [google_project_service.apis]
}
