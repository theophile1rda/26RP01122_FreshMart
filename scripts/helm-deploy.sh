#!/usr/bin/env bash
set -euo pipefail

VERSION="${1:-1.0.0}"
RELEASE_NAME="${2:-freshmart}"
NAMESPACE="${3:-freshmart}"

echo "[helm] Linting Helm chart..."
helm lint ./helm/freshmart

echo "[helm] Packaging Helm chart..."
mkdir -p dist-helm
helm package ./helm/freshmart --version "${VERSION}" --app-version "${VERSION}" -d dist-helm

echo "[helm] Loading images into Minikube if available..."
if command -v minikube >/dev/null 2>&1 && minikube status >/dev/null 2>&1; then
  minikube image load "freshmart-api:${VERSION}" || true
  minikube image load "freshmart-web:${VERSION}" || true
fi

echo "[helm] Upgrading/Installing release '${RELEASE_NAME}' in namespace '${NAMESPACE}'..."
helm upgrade --install "${RELEASE_NAME}" ./helm/freshmart \
  --namespace "${NAMESPACE}" \
  --create-namespace \
  --set api.image.tag="${VERSION}" \
  --set web.image.tag="${VERSION}" \
  --atomic \
  --wait \
  --timeout 5m

echo "[helm] Running Helm verification tests..."
helm test "${RELEASE_NAME}" -n "${NAMESPACE}"
