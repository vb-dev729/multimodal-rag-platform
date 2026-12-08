from fastapi import FastAPI, UploadFile, File, HTTPException

from backend.app.ingestion.document_processor import process_pdf


app = FastAPI(
    title="Multimodal RAG Platform",
    description="AI-powered document intelligence platform",
    version="0.2.0"
)


MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB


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


@app.post("/documents/extract")
async def extract_document(file: UploadFile = File(...)):

    # Validate filename
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is missing."
        )

    # Read uploaded file
    pdf_bytes = await file.read(MAX_FILE_SIZE + 1)

    # Validate file size
    if len(pdf_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 20 MB limit."
        )

    try:

        result = process_pdf(
            pdf_bytes=pdf_bytes,
            filename=file.filename
        )

        return result

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    finally:

        await file.close()