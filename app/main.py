from fastapi import FastAPI

app = FastAPI(title="Demo API")


@app.get("/")
def root():
    return {"message": "Hello from FastAPI on Kubernetes"}


@app.get("/health")
def health():
    # Used by Kubernetes liveness/readiness probes
    return {"status": "ok"}
