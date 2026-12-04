# Kubernetes Basics

## Concepts
- **Cluster:** the control plane plus the machines (nodes) that run your app
- **Node:** a machine that runs pods (on Fargate: one small VM per pod)
- **Pod:** one running copy of your container
- **Deployment:** keeps N pods running, and replaces them on crash or update
- **Service:** a stable name and IP in front of the pods
- **Ingress:** exposes a Service to the internet (on AWS: creates an ALB)
- **HPA:** adds and removes pods based on CPU
- **Namespace:** a folder that groups resources (`default`, `kube-system`, ...)
- **Label:** a tag like `app: testing` that links objects together

## How traffic flows
```
Internet → Ingress (ALB) → Service → Pods
```

## Run a simple app
1. Save as `hello.yaml`:
   ```yaml
   apiVersion: apps/v1
   kind: Deployment
   metadata: { name: hello }
   spec:
     replicas: 2
     selector: { matchLabels: { app: hello } }
     template:
       metadata: { labels: { app: hello } }
       spec:
         containers:
           - name: web
             image: nginx
             ports: [{ containerPort: 80 }]
   ---
   apiVersion: v1
   kind: Service
   metadata: { name: hello }
   spec:
     selector: { app: hello }
     ports: [{ port: 80, targetPort: 80 }]
   ```
2. Create it:
   ```bash
   kubectl apply -f hello.yaml
   ```
3. Check it:
   ```bash
   kubectl get pods -l app=hello
   ```
   Wait for `Running`.
4. Open it from your machine:
   ```bash
   kubectl port-forward svc/hello 8080:80
   ```
   Then browse to http://localhost:8080.
5. Scale it:
   ```bash
   kubectl scale deploy/hello --replicas=3
   ```
6. Remove it:
   ```bash
   kubectl delete -f hello.yaml
   ```

## Run this app locally (Docker Desktop)
Run these commands from the repo root, not from `ks/`.

1. **Turn on Kubernetes:** Docker Desktop → Settings → Kubernetes → Enable Kubernetes → Apply.
2. **Point kubectl at it:**
   ```bash
   kubectl config use-context docker-desktop
   ```
3. **Build the image:** Docker Desktop's cluster uses your local images, so there's no push.
   ```bash
   docker build -t fastapi-app:latest .
   ```
4. **Deploy and test:** uses `ks/deployment.yaml` (2 pods) and `ks/service.yaml` (NodePort 30080).
   ```bash
   kubectl apply -f ks/
   kubectl get pods -l app=fastapi-app      # wait for 1/1 Running
   curl http://localhost:30080/health       # {"status":"ok"}
   ```
5. **After code changes:**
   ```bash
   docker build -t fastapi-app:latest . && kubectl rollout restart deploy/fastapi-app
   ```
6. **Remove:**
   ```bash
   kubectl delete -f ks/
   ```
7. **Back to AWS:**
   ```bash
   aws eks update-kubeconfig --name <cluster> --region <region>
   ```

- Locally there's one node (your computer). If pods stay `Pending`, raise CPU and memory in Docker Desktop → Settings → Resources.
- `app.yaml` won't work locally: the SecurityGroupPolicy and ALB Ingress only exist on EKS.

## Everyday commands
```bash
kubectl config current-context          # which cluster am I talking to?
kubectl get pods                        # list pods
kubectl get all                         # pods, services, deployments
kubectl describe pod <pod>              # details + Events (why it fails)
kubectl logs <pod>                      # container output
kubectl logs <pod> --previous           # output before the last crash
kubectl logs -l app=<app> -f            # follow logs of all app pods
kubectl apply -f <file>.yaml            # create or update from a file
kubectl delete -f <file>.yaml           # remove what the file created
kubectl rollout restart deploy/<app>    # restart pods (e.g. new image)
kubectl rollout status deploy/<app>     # wait for a rollout to finish
kubectl get events --sort-by=.lastTimestamp
```
- Add `-n <namespace>` to work outside `default`
- Add `-A` to see all namespaces

## Pod status
- **Pending:** not scheduled yet. Check `describe` → Events
- **ContainerCreating:** pulling the image and starting
- **Running:** container is up (`READY 1/1` means it passes its health check)
- **CrashLoopBackOff:** container keeps crashing. Check `logs --previous`
- **ImagePullBackOff:** wrong image name or no permission to pull it

## Debugging order
1. `kubectl get pods`: what's the status?
2. `kubectl describe pod <pod>`: read Events at the bottom
3. `kubectl logs <pod>` (or `--previous`): read the app's error
