import os
import uuid
import logging
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse

from app.config import UPLOAD_DIR, MAX_FILE_SIZE_MB
from app.models import JobStatus, JobResponse, JobResult, TranscriptionResult
from app.audio_utils import validate_audio_file, cleanup_files
from app.transcriber import transcribe_file, get_model

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

jobs: dict[str, dict] = {}

executor = ThreadPoolExecutor(max_workers=3)


@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    get_model()
    yield
    executor.shutdown(wait=False)


app = FastAPI(
    title="Audio Transcription Service",
    description="A simple transcription pipeline that converts audio to text with timestamps.",
    version="1.0.0",
    lifespan=lifespan,
)


def process_transcription(job_id: str, file_path: str):
    try:
        jobs[job_id]["status"] = JobStatus.PROCESSING
        result = transcribe_file(file_path)
        jobs[job_id]["status"] = JobStatus.COMPLETED
        jobs[job_id]["result"] = result
    except Exception as e:
        logger.error(f"Transcription failed for job {job_id}: {e}")
        jobs[job_id]["status"] = JobStatus.FAILED
        jobs[job_id]["error"] = str(e)
    finally:
        cleanup_files(file_path)


@app.post("/transcribe", response_model=JobResponse)
async def upload_and_transcribe(file: UploadFile = File(...)):
    # Validate file format
    if not validate_audio_file(file.filename):
        raise HTTPException(status_code=400, detail="Unsupported audio format.")

    # Validate file size
    content = await file.read()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise HTTPException(status_code=413, detail=f"File exceeds {MAX_FILE_SIZE_MB}MB limit.")

    # Save uploaded file
    job_id = str(uuid.uuid4())
    ext = os.path.splitext(file.filename)[1]
    file_path = os.path.join(UPLOAD_DIR, f"{job_id}{ext}")

    with open(file_path, "wb") as f:
        f.write(content)

    # Register job and submit to background worker
    jobs[job_id] = {"status": JobStatus.PENDING, "result": None, "error": None}
    executor.submit(process_transcription, job_id, file_path)

    return JobResponse(job_id=job_id, status=JobStatus.PENDING, message="Transcription job submitted.")


@app.get("/transcribe/{job_id}", response_model=JobResult)
async def get_transcription(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found.")

    job = jobs[job_id]
    return JobResult(
        job_id=job_id,
        status=job["status"],
        result=job.get("result"),
        error=job.get("error"),
    )


@app.post("/transcribe/sync", response_model=TranscriptionResult)
async def transcribe_sync(file: UploadFile = File(...)):
    if not validate_audio_file(file.filename):
        raise HTTPException(status_code=400, detail="Unsupported audio format.")

    content = await file.read()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise HTTPException(status_code=413, detail=f"File exceeds {MAX_FILE_SIZE_MB}MB limit.")

    job_id = str(uuid.uuid4())
    ext = os.path.splitext(file.filename)[1]
    file_path = os.path.join(UPLOAD_DIR, f"{job_id}{ext}")

    with open(file_path, "wb") as f:
        f.write(content)

    try:
        result = transcribe_file(file_path)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {str(e)}")
    finally:
        cleanup_files(file_path)


@app.get("/health")
async def health():
    return {"status": "ok"}
