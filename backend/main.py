
from fastapi import FastAPI

app = FastAPI(
    title="OpsPilot AI",
    description="Intelligent Software Incident Investigation Platform",
    version="0.1.0"
)


@app.get("/")
def home():
    return {
        "project": "OpsPilot AI",
        "message": "Welcome to OpsPilot AI",
        "version": "0.1.0"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "opspilot-backend"
    }
