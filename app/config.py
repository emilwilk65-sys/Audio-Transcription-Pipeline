import os

# Whisper model size: tiny, base, small, medium, large
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")

# Audio preprocessing defaults
TARGET_SAMPLE_RATE = 16000
TARGET_CHANNELS = 1

# Upload settings
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "uploads")
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "500"))

# Chunking settings for long audio (seconds)
CHUNK_DURATION = int(os.getenv("CHUNK_DURATION", "300"))  # 5 minutes

# Supported audio formats
SUPPORTED_FORMATS = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".webm"}
