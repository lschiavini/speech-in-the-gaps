import math
import os, sys, time, json, hashlib, resource, subprocess
from pathlib import Path
import numpy as np
import soundfile as sf
from huggingface_hub import snapshot_download
from whisper_normalizer.english import EnglishTextNormalizer
import jiwer

W = Path("work")
R = Path("results")
norm = EnglishTextNormalizer()


def clean(s):
    return norm(s.replace("’", "'").replace("—", " ").replace("–", " ")).strip()


def score(ref, hyp):
    a, b = clean(ref), clean(hyp)
    x = jiwer.process_words(a, b)
    y = jiwer.process_characters(a, b)
    return dict(
        n=len(a.split()),
        sub=x.substitutions,
        ins=x.insertions,
        delete=x.deletions,
        chars=len(a),
        ced=y.substitutions + y.insertions + y.deletions,
    )


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load(p):
    a, s = sf.read(p, dtype="float32")
    assert s == 16000 and a.ndim == 1
    return a


def json_record(x):
    """Publish undefined decoder statistics as JSON null, never as a numeric zero."""
    if isinstance(x, dict):
        return {k: json_record(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)):
        return [json_record(v) for v in x]
    return None if isinstance(x, float) and not math.isfinite(x) else x


def save(path, record):
    with open(path, "a") as f:
        print(
            json.dumps(json_record(record), ensure_ascii=False, allow_nan=False), file=f
        )


def rows(path):
    return (
        [json.loads(l) for l in Path(path).read_text().splitlines()]
        if Path(path).exists()
        else []
    )


def stats(s):
    from collections import Counter

    w = clean(s).split()
    return dict(
        words=len(w),
        repeats=max(Counter(zip(w, w[1:], w[2:], w[3:])).values(), default=0),
        digest=sha(s.encode()),
    )


def chunks(samples):
    # 20 ms frames, 300 ms smoothing, 400 ms pause, 5–30 s chunks.
    n = len(samples) // 320
    rms = np.sqrt(np.mean(samples[: n * 320].reshape(n, 320) ** 2, axis=1))
    level = np.convolve(rms, np.ones(15) / 15, mode="same")
    threshold = np.percentile(level, 15) * 1.5
    start = 0
    while n - start > 1500:
        window = level[start + 250 : start + 1500]
        run = 0
        for i, value in enumerate(window):
            run = run + 1 if value < threshold else 0
            if run == 20:
                pivot = i - 10
                break
        else:
            pivot = int(np.argmin(window))
        end = start + 250 + pivot
        yield start * 320, samples[start * 320 : end * 320]
        start = end
    yield start * 320, samples[start * 320 :]


models = {
    "distil": ("distil-whisper-large-v3", "e1c3c155644be59f8b477c0186719442f7e3fbb0"),
    "large": ("whisper-large-v3-mlx", "49e6aa286ad60c14352c404340ded53710378a11"),
    "turbo": ("whisper-large-v3-turbo", "a4aaeec0636e6fef84abdcbe3544cb2bf7e9f6fb"),
    "small": ("whisper-small-mlx", "45f3915923c7a79a5a5b5a7d909d39aeb0e5630e"),
}


class Whisper:
    def __init__(self, name):
        import mlx.core as mx
        import mlx_whisper
        from mlx_whisper.transcribe import ModelHolder

        repo, rev = models[name]
        self.path = snapshot_download(
            "mlx-community/" + repo,
            revision=rev,
            allow_patterns=["config.json", "weights*"],
        )
        model = ModelHolder.get_model(self.path, mx.float16)
        decode = model.decode

        def hook(*args, **kw):
            d = decode(*args, **kw)
            self.trace.append(
                dict(
                    t=float(d.temperature),
                    ns=float(d.no_speech_prob),
                    lp=float(d.avg_logprob),
                    cr=float(d.compression_ratio),
                    tokens=len(d.tokens),
                )
            )
            return d

        model.decode = hook
        self.mx = mx
        self.transcribe = mlx_whisper.transcribe

    def run(self, x, seed, greedy=False, lang="en"):
        self.mx.random.seed(seed)
        self.trace = []
        out = self.transcribe(
            x,
            path_or_hf_repo=self.path,
            language=lang,
            condition_on_previous_text=False,
            **({"temperature": 0.0} if greedy else {}),
        )
        # "returned" is after the library’s own internal suppression.
        self.returned = [
            (float(s["start"]), s["text"].strip())
            for s in out["segments"]
            if s["text"].strip()
        ]
        self.library_text = out["text"]
        self.confidence = [
            [float(s["no_speech_prob"]), float(s["avg_logprob"])]
            for s in out["segments"]
            if s["text"].strip()
        ]
        return [
            (float(s["start"]), s["text"].strip())
            for s in out["segments"]
            if s["no_speech_prob"] <= 0.6
            and s["avg_logprob"] >= -1
            and s["text"].strip()
        ]


def joined(z):
    return " ".join(s for t, s in z)


def pause():
    return load(W / "jobs.wav")[5319360:5402240]


class Onnx:
    def __init__(self, name):
        from sherpa_onnx import OfflineRecognizer as ASR

        p = onnx_dir(name)

        def files(*args):
            return [str(p / f) for f in args]

        if name == "moonshine":
            self.m = ASR.from_moonshine(
                *files(
                    "preprocess.onnx",
                    "encode.int8.onnx",
                    "uncached_decode.int8.onnx",
                    "cached_decode.int8.onnx",
                    "tokens.txt",
                ),
                num_threads=4,
            )
        else:
            self.m = ASR.from_transducer(
                *files(
                    "encoder.int8.onnx",
                    "decoder.int8.onnx",
                    "joiner.int8.onnx",
                    "tokens.txt",
                ),
                num_threads=4,
                model_type="nemo_transducer",
            )

    def run(self, x, seed, greedy=False, lang="en"):
        stream = self.m.create_stream()
        stream.accept_waveform(16000, x)
        self.m.decode_stream(stream)
        self.trace = []
        return [(0, stream.result.text)]


class Tiny:
    def run(self, x, seed, greedy=False, lang="en"):
        model = "english" if lang == "en" else "pt"
        data = subprocess.run(
            ["work/run", f"work/{model}.tzf", "work/vad.onnx", lang],
            input=x.astype("<f4").tobytes(),
            capture_output=True,
            check=True,
        ).stdout
        self.trace = []
        return [
            (a[0]["start"], " ".join(y["text"] for y in a))
            for a in map(json.loads, data.splitlines())
            if a
        ]


def make(name):
    if name in kirinki_files:
        return Kirinki(name)
    return Tiny() if name == "tiny" else Whisper(name) if name in models else Onnx(name)


def reset_sampler(seed, mode):
    import mlx.core as mx
    import mlx_whisper.decoding as d

    mx.random.seed(seed)
    if mode == "fresh":
        key = mx.random.key(seed)
        d.categorical = mx.compile(
            lambda logits, temp: mx.random.categorical(logits / temp, key=key)
        )
    elif mode == "stream":
        d.categorical = lambda logits, temp: mx.random.categorical(logits / temp)


kirinki_files = {"k110": "110M.kbin", "global": "Global.kbin"}


class Kirinki:
    def __init__(self, name):
        import ctypes as c

        # One model per worker. The native shim stores one resident handle.
        self.lib = c.CDLL(str(W / "kirinki.dylib"))
        self.lib.open_asr.argtypes = [c.c_char_p, c.c_bool]
        self.lib.recognize.argtypes = [c.c_void_p, c.c_size_t, c.c_char_p]
        self.lib.recognize.restype = c.c_char_p
        self.lib.kirinki_last_error.restype = c.c_char_p
        if self.lib.open_asr(os.fsencode(W / kirinki_files[name]), name == "global"):
            raise RuntimeError(self.lib.kirinki_last_error())

    def run(self, x, seed, greedy=False, lang="en"):
        self.trace = []
        y = np.ascontiguousarray(x, dtype=np.float32)
        text = self.lib.recognize(y.ctypes.data, len(y), lang.encode())
        if text is None:
            raise RuntimeError(self.lib.kirinki_last_error())
        return [(0, text.decode())]


def onnx_dir(name):
    return W / (
        "sherpa-onnx-"
        + dict(
            v3="nemo-parakeet-tdt-0.6b-v3-int8",
            parakeet="nemo-parakeet_tdt_transducer_110m-en-36000-int8",
            moonshine="moonshine-base-en-int8",
        )[name]
    )
