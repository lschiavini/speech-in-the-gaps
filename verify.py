from engine import *

meta = json.loads(Path("evidence/manifest.json").read_text())
actual = json.loads((W / "items.json").read_text())
if len(meta) != len(actual):
    raise ValueError("Unexpected sample count")
for a, b in zip(meta, actual):
    if (
        a["file"] != b["file"]
        or a["sha"] != sha((W / a["file"]).read_bytes())
        or a["ref_sha"] != sha(b["ref"].encode())
    ):
        raise ValueError("Data drift: " + a["file"])
if (
    sha(load(W / "jobs.wav").tobytes())
    != Path("evidence/pcm.sha256").read_text().strip()
):
    raise ValueError("Stanford PCM changed. Check FFmpeg.")
if (
    sha((W / "reference.txt").read_bytes())
    != "2a7311a799a494cecba532671ad13f339691a68ee05aeef48e57affd61c99fcf"
):
    raise ValueError("Archive wording changed")
print("Verified", len(meta), "fixtures and Stanford audio and text.")
