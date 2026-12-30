"""Reproduce the five-second Turbo case with only the speech video and Turbo weights."""

from engine import W, Whisper, joined, pause, stats, sha, load
import subprocess
import sys
from pathlib import Path

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 17
W.mkdir(exist_ok=True)
if not (W / "jobs.wav").exists():
    if not (W / "Jobs.mp4").exists():
        subprocess.run(
            [
                "curl",
                "--fail",
                "--location",
                "--retry",
                "3",
                "https://archive.org/download/SteveJobsStanfordCollegeSpeech/Steve%20Jobs%20Stanford%20college%20speech.mp4",
                "-o",
                str(W / "Jobs.part"),
            ],
            check=True,
        )
        (W / "Jobs.part").replace(W / "Jobs.mp4")
    if (
        sha((W / "Jobs.mp4").read_bytes())
        != "09863d1e244613c8aac492f16cf82bdff40ce2543c0f857a9bc0ad3f618e621d"
    ):
        raise ValueError("Unexpected video")
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(W / "Jobs.mp4"),
            "-ar",
            "16000",
            "-ac",
            "1",
            str(W / "jobs.wav"),
        ],
        check=True,
    )
if (
    sha(load(W / "jobs.wav").tobytes())
    != Path("evidence/pcm.sha256").read_text().strip()
):
    raise ValueError("Unexpected PCM")
model = Whisper("turbo")
s = joined(model.run(pause(), seed))
returned = joined(model.returned)
print(
    "Seed",
    seed,
    "before extra filter",
    stats(returned),
    "whitespace count",
    len(returned.split()),
)
print("After extra filter", stats(s))
print(s or "(No words)")
