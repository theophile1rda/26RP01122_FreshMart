#!/usr/bin/env bash
set -euo pipefail

VERSION="${1:-1.0.0}"

echo "[k8s] Ensuring Minikube cluster is running..."
minikube status >/dev/null 2>&1 || minikube start --driver=docker --cpus=2 --memory=4096
minikube addons enable ingress

echo "[k8s] Building FreshMart Docker images..."
docker build -t "freshmart-api:${VERSION}" -t freshmart-api:1.0.0 ./backend
docker build -t "freshmart-web:${VERSION}" -t freshmart-web:1.0.0 ./frontend

echo "[k8s] Loading images into Minikube..."
minikube image load "freshmart-api:${VERSION}"
minikube image load "freshmart-web:${VERSION}"

echo "[k8s] Applying Kubernetes manifests..."
kubectl apply -f k8s/

kubectl set image deployment/api api="freshmart-api:${VERSION}" -n freshmart
kubectl set image deployment/web web="freshmart-web:${VERSION}" -n freshmart

echo "[k8s] Waiting for rollouts (zero-downtime rolling update)..."
kubectl rollout status deployment/postgres -n freshmart --timeout=120s
kubectl rollout status deployment/api -n freshmart --timeout=120s
kubectl rollout status deployment/web -n freshmart --timeout=120s

echo "[k8s] Service URL:"
minikube service web -n freshmart --url
