param(
    [string]$Version = "1.0.0"
)

$ErrorActionPreference = "Stop"

Write-Host "[k8s] Checking Minikube cluster..."
minikube status 2>$null
if ($LASTEXITCODE -ne 0) {
    minikube start --driver=docker --cpus=2 --memory=4096
}
minikube addons enable ingress

Write-Host "[k8s] Building Docker images..."
docker build -t "freshmart-api:$Version" -t freshmart-api:1.0.0 ./backend
docker build -t "freshmart-web:$Version" -t freshmart-web:1.0.0 ./frontend

Write-Host "[k8s] Loading images into Minikube..."
minikube image load "freshmart-api:$Version"
minikube image load "freshmart-web:$Version"

Write-Host "[k8s] Applying Kubernetes manifests..."
kubectl apply -f k8s/
kubectl set image deployment/api "api=freshmart-api:$Version" -n freshmart
kubectl set image deployment/web "web=freshmart-web:$Version" -n freshmart

kubectl rollout status deployment/postgres -n freshmart --timeout=120s
kubectl rollout status deployment/api -n freshmart --timeout=120s
kubectl rollout status deployment/web -n freshmart --timeout=120s

minikube service web -n freshmart --url
