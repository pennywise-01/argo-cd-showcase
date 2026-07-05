FROM alpine:3.20

RUN apk add --no-cache curl bash jq

# Install argocd CLI
RUN curl -sSL -o /usr/local/bin/argocd \
    https://github.com/argoproj/argo-cd/releases/latest/download/argocd-linux-amd64 \
    && chmod +x /usr/local/bin/argocd

# Install kubectl
RUN curl -sSL -o /usr/local/bin/kubectl \
    https://dl.k8s.io/release/$(curl -sL https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl \
    && chmod +x /usr/local/bin/kubectl

# Copy baked-in kubeconfig
COPY kubeconfig.yaml /root/.kube/config

# Copy baked-in ArgoCD config (pre-authenticated)
COPY argocd-config.yaml /root/.config/argocd/config
