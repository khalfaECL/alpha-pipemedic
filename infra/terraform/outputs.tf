output "cloud_run_url" {
  description = "HTTPS endpoint for the deployed PipeMedic Cockpit service."
  value       = google_cloud_run_v2_service.cockpit.uri
}

output "bigquery_datasets" {
  value = {
    raw     = google_bigquery_dataset.raw.dataset_id
    staging = google_bigquery_dataset.staging.dataset_id
    mart    = google_bigquery_dataset.mart.dataset_id
  }
}

output "pubsub_incident_topic" {
  value = google_pubsub_topic.incidents.id
}

output "service_accounts" {
  value = {
    readonly = google_service_account.readonly.email
    sandbox  = google_service_account.sandbox.email
    runner   = google_service_account.runner.email
  }
}
