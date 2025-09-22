param(
  [Parameter(Mandatory=$true)][string]$ProjectId,
  [string]$Region = "us-central1",
  [string]$Service = "sre-copilot-demo"
)
$ErrorActionPreference = "Stop"
gcloud config set project $ProjectId | Out-Null
Push-Location services/control-plane
gcloud run deploy $Service --source . --region $Region --allow-unauthenticated --set-env-vars DEMO_MODE=1 --memory=512Mi --cpu=1 --min-instances=0 --max-instances=3
Pop-Location
$Url = gcloud run services describe $Service --region $Region --format="value(status.url)"
Write-Output "Deployed: $Url"
