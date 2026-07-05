#!/bin/sh
# Log in to ArgoCD on container start
argocd login argocd.local --username admin --password '<ARGOCD_ADMIN_PASSWORD>' --insecure --grpc-web 2>/dev/null

# Execute the command passed by Jenkins (usually "cat" to keep container alive)
exec "$@"
