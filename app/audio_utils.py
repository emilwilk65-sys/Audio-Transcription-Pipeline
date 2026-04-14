import os
import subprocess
import tempfile
from pathlib import Path

from app.config import TARGET_SAMPLE_RATE, TARGET_CHANNELS, SUPPORTED_FORMATS


def validate_audio_file(filename: str) -> bool:
    ext = Path(filename).suffix.lower()
    return ext in SUPPORTED_FORMATS


def convert_to_wav(input_path: str, output_path: str = None) -> str:
    if output_path is None:
        output_path = tempfile.mktemp(suffix=".wav")

    cmd = [
        "ffmpeg", "-y",
        "-i", input_path,
        "-ac", str(TARGET_CHANNELS),
        "-ar", str(TARGET_SAMPLE_RATE),
        "-sample_fmt", "s16",
        output_path,
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg conversion failed: {result.stderr}")

    return output_path


def get_audio_duration(file_path: str) -> float:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        file_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFprobe failed: {result.stderr}")
    return float(result.stdout.strip())


def split_audio(file_path: str, chunk_duration: int) -> list[str]:
    total_duration = get_audio_duration(file_path)

    if total_duration <= chunk_duration:
        return [file_path]

    chunks = []
    start = 0
    chunk_index = 0

    while start < total_duration:
        chunk_path = tempfile.mktemp(suffix=f"_chunk{chunk_index}.wav")
        cmd = [
            "ffmpeg", "-y",
            "-i", file_path,
            "-ss", str(start),
            "-t", str(chunk_duration),
            "-ac", str(TARGET_CHANNELS),
            "-ar", str(TARGET_SAMPLE_RATE),
            chunk_path,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg split failed at chunk {chunk_index}: {result.stderr}")

        chunks.append(chunk_path)
        start += chunk_duration
        chunk_index += 1

    return chunks


def cleanup_files(*paths: str):
    for path in paths:
        try:
            if path and os.path.exists(path):
                os.remove(path)
        except OSError:
            pass
