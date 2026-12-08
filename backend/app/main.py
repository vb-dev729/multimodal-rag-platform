from fastapi import FastAPI

# Initialize FastAPI application
app = FastAPI(
    title="Multimodal RAG Platform",
    description="AI-powered document intelligence platform",
    version="0.1.0"
)


@app.get("/")
def home():
    return {
        "message": "Welcome to Multimodal RAG Platform",
        "status": "Backend is running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }