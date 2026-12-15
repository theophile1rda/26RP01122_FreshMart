param(
    [string]$Version = "1.0.0",
    [string]$ReleaseName = "freshmart",
    [string]$Namespace = "freshmart"
)

$ErrorActionPreference = "Stop"

Write-Host "[helm] Linting Helm chart..."
helm lint ./helm/freshmart

New-Item -ItemType Directory -Force -Path dist-helm | Out-Null
helm package ./helm/freshmart --version $Version --app-version $Version -d dist-helm

if (Get-Command minikube -ErrorAction SilentlyContinue) {
    minikube image load "freshmart-api:$Version" 2>$null
    minikube image load "freshmart-web:$Version" 2>$null
}

Write-Host "[helm] Deploying release '$ReleaseName' to namespace '$Namespace'..."
helm upgrade --install $ReleaseName ./helm/freshmart `
  --namespace $Namespace `
  --create-namespace `
  --set "api.image.tag=$Version" `
  --set "web.image.tag=$Version" `
  --atomic `
  --wait `
  --timeout 5m

helm test $ReleaseName -n $Namespace
