import whisper
import logging

from app.config import WHISPER_MODEL, CHUNK_DURATION
from app.models import Segment, TranscriptionResult
from app.audio_utils import convert_to_wav, split_audio, get_audio_duration, cleanup_files

logger = logging.getLogger(__name__)

# Load model once at module level to avoid reloading per request
_model = None


def get_model():
    """Lazy-load Whisper model (singleton)."""
    global _model
    if _model is None:
        logger.info(f"Loading Whisper model: {WHISPER_MODEL}")
        _model = whisper.load_model(WHISPER_MODEL)
        logger.info("Whisper model loaded successfully")
    return _model


def transcribe_file(file_path: str) -> TranscriptionResult:
    # Step 1: Convert to normalized WAV
    wav_path = convert_to_wav(file_path)
    temp_files = [wav_path]

    try:
        duration = get_audio_duration(wav_path)

        # Step 2: Split long files into chunks
        chunks = split_audio(wav_path, CHUNK_DURATION)
        if len(chunks) > 1:
            temp_files.extend(chunks)

        # Step 3: Transcribe each chunk
        model = get_model()
        all_segments = []
        full_text_parts = []
        detected_language = None
        time_offset = 0.0

        for chunk_path in chunks:
            result = model.transcribe(chunk_path, verbose=False)

            if detected_language is None:
                detected_language = result.get("language")

            for seg in result.get("segments", []):
                all_segments.append(Segment(
                    start=round(seg["start"] + time_offset, 2),
                    end=round(seg["end"] + time_offset, 2),
                    text=seg["text"].strip(),
                ))

            full_text_parts.append(result.get("text", "").strip())

            # Offset timestamps for next chunk
            if len(chunks) > 1:
                chunk_duration = get_audio_duration(chunk_path)
                time_offset += chunk_duration

        return TranscriptionResult(
            full_text=" ".join(full_text_parts),
            segments=all_segments,
            language=detected_language,
            duration=round(duration, 2),
        )

    finally:
        cleanup_files(*temp_files)
