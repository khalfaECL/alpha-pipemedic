variable "project_id" {
  description = "GCP Project ID for PipeMedic deployment (keep billing OFF until ready)."
  type        = string
}

variable "region" {
  description = "GCP region for Cloud Run and Pub/Sub (EU residency default)."
  type        = string
  default     = "europe-west1"
}

variable "bq_location" {
  description = "BigQuery multi-region/region location for GDPR residency."
  type        = string
  default     = "EU"
}

variable "container_image" {
  description = "Artifact Registry image URI for the PipeMedic Cloud Run service."
  type        = string
}

variable "raw_dataset_id" {
  type    = string
  default = "pipemedic_raw"
}

variable "staging_dataset_id" {
  type    = string
  default = "pipemedic_staging"
}

variable "mart_dataset_id" {
  type    = string
  default = "pipemedic_mart"
}

variable "llm_secret_id" {
  description = "Secret Manager secret ID storing the LLM provider API key."
  type        = string
  default     = "pipemedic-llm-api-key"
}

variable "labels" {
  type = map(string)
  default = {
    project    = "pipemedic"
    managed_by = "terraform"
    env        = "demo"
  }
}
