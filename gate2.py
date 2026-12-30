"""Use exactly the original gate on each follow-up waveform. Independent of outputs."""

from engine import R, W, load, sha
import json
from silero_vad import load_silero_vad, get_speech_timestamps
import torch


def run():
    torch.set_num_threads(1)
    model = load_silero_vad(onnx=True)
    decisions = {}
    for x in json.loads((R / "pool-manifest.json").read_text()):
        path = W / x["file"]
        assert sha(path.read_bytes()) == x["audio"]
        decisions[x["file"]] = bool(
            get_speech_timestamps(
                torch.tensor(load(path)),
                model,
                sampling_rate=16000,
                threshold=0.5,
                min_speech_duration_ms=250,
            )
        )
    (R / "pool-gate.json").write_text(json.dumps(decisions, indent=1))
    print(len(decisions), "clips, rejected", sum(not v for v in decisions.values()))


if __name__ == "__main__":
    run()
