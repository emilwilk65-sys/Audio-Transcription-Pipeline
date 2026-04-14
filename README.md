# Audio Transcription Pipeline

A simple, scalable transcription service that converts audio files into text with per-segment timestamps.

## Architecture Overview

```
Client (upload) → FastAPI → Audio Preprocessing (FFmpeg) → Whisper Model → JSON Response
                     ↓
              Background Worker (ThreadPool)
                     ↓
              Job Store (in-memory / Redis in production)
```

## Design Decisions

### Why FastAPI?
FastAPI provides async support out of the box, automatic OpenAPI documentation, and built-in request validation with Pydantic. It is lightweight and well-suited for ML serving backends.

### Why OpenAI Whisper?
Whisper is open-source, supports 90+ languages, and provides segment-level timestamps without extra configuration. It works reliably across different audio quality levels and does not require fine-tuning for general transcription.

### Audio Format Handling
All uploaded audio (MP3, WAV, FLAC, OGG, M4A, WebM) is normalized to **16kHz mono WAV** using FFmpeg before being passed to Whisper. This ensures consistent model input regardless of the source format.

### Long Audio Files
Files longer than 5 minutes (configurable via `CHUNK_DURATION`) are split into chunks using FFmpeg. Each chunk is transcribed independently and results are merged with corrected timestamps. This prevents memory issues and allows parallel processing.

### Async vs Sync Processing
The service exposes two transcription modes:
- **`POST /transcribe`** — Async: returns a job ID immediately. The client polls `GET /transcribe/{job_id}` for results. Suitable for long files.
- **`POST /transcribe/sync`** — Sync: blocks until transcription completes. Suitable for short audio.

### Concurrency
Background transcription uses a `ThreadPoolExecutor` (3 workers by default). In production, this would be replaced with a task queue (Celery + Redis, or Kafka) and horizontally scaled with Kubernetes.

### Storage (Production Path)
- **Audio files**: Object storage (AWS S3, MinIO)
- **Transcripts**: PostgreSQL or Elasticsearch for search
- **Embeddings**: Vector database (Qdrant, Pinecone) for semantic retrieval

In this demo, files are stored locally in `uploads/` and job state is kept in memory.

### Retry & Recovery
The background worker catches failures and marks jobs as `FAILED` with error details. In production, a queue system with automatic retry (exponential backoff) and dead-letter handling would be used.

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/transcribe` | Upload audio, get job ID (async) |
| GET | `/transcribe/{job_id}` | Check job status and get results |
| POST | `/transcribe/sync` | Upload and get transcription directly |
| GET | `/health` | Health check |

### Example Response (Transcription Result)

```json
{
  "full_text": "Hello, this is a test recording.",
  "segments": [
    {
      "start": 0.0,
      "end": 2.48,
      "text": "Hello, this is a test recording."
    }
  ],
  "language": "en",
  "duration": 3.12
}
```

## Quick Start

### Prerequisites
- Python 3.11+
- FFmpeg installed (`apt install ffmpeg` or `brew install ffmpeg`)

### Local Setup

```bash
# Clone the repository
git clone <repo-url>
cd transcription-pipeline

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# Install dependencies
pip install -r requirements.txt

# Run the server
uvicorn app.main:app --reload --port 8000
```

### Docker

```bash
docker build -t transcription-service .
docker run -p 8000:8000 transcription-service
```

### Test with curl

```bash
# Async transcription
curl -X POST http://localhost:8000/transcribe \
  -F "file=@sample.wav"

# Check result
curl http://localhost:8000/transcribe/<job_id>

# Sync transcription
curl -X POST http://localhost:8000/transcribe/sync \
  -F "file=@sample.wav"
```

API docs available at: `http://localhost:8000/docs`

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `WHISPER_MODEL` | `base` | Whisper model size (tiny/base/small/medium/large) |
| `UPLOAD_DIR` | `uploads` | Directory for temporary audio files |
| `MAX_FILE_SIZE_MB` | `500` | Maximum upload file size |
| `CHUNK_DURATION` | `300` | Chunk size in seconds for long audio |

## Trade-offs

- **In-memory job store**: Simple for demo; would use Redis or PostgreSQL in production for persistence across restarts.
- **ThreadPoolExecutor**: Good for a single-server demo; production would use distributed task queue.
- **Whisper `base` model**: Balances speed and accuracy. Use `large` for better accuracy at the cost of GPU memory and latency.
- **No authentication**: Would add API key or OAuth2 in production.

## Project Structure

```
├── app/
│   ├── __init__.py
│   ├── main.py           # FastAPI application and endpoints
│   ├── transcriber.py     # Whisper transcription logic
│   ├── audio_utils.py    # Audio format conversion and chunking
│   ├── models.py         # Pydantic request/response models
│   └── config.py         # Configuration constants
├── Dockerfile
├── requirements.txt
├── .gitignore
└── README.md
```
