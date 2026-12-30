"""Fresh-process first call followed by steady-state calls. Resident memory is process-specific."""

from engine import *
import psutil, threading


def measure(name):
    source = load(W / "jobs.wav")[27 * 16000 : 35 * 16000]
    process = psutil.Process()
    peak = 0
    stop = threading.Event()

    def monitor():
        nonlocal peak
        while not stop.is_set():
            try:
                peak = max(
                    peak,
                    process.memory_info().rss
                    + sum(c.memory_info().rss for c in process.children()),
                )
            except psutil.Error:
                pass
            stop.wait(0.02)

    th = threading.Thread(target=monitor, daemon=True)
    th.start()
    t = time.perf_counter()
    m = make(name)
    times = []
    for i in range(31):
        text = joined(m.run(source, 0))
        times.append(time.perf_counter() - t)
        if "honored" not in text.lower() and "honoured" not in text.lower():
            print(name, stats(text))
        t = time.perf_counter()
    stop.set()
    th.join()
    if name == "tiny":
        files = [W / "english.tzf", W / "vad.onnx"]
    elif name in kirinki_files:
        files = [W / kirinki_files[name]]
    elif name in models:
        files = list(Path(m.path).glob("weights.*"))
    else:
        files = list(onnx_dir(name).glob("*.onnx")) + list(
            onnx_dir(name).glob("*.weights")
        )
    peak = max(peak, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(
        R / "timing.jsonl",
        dict(
            model=name,
            seconds=8,
            cold=times[0],
            warm=times[1:],
            peak_rss=peak,
            bytes=sum(f.stat().st_size for f in files),
            weights=[
                hashlib.file_digest(f.open("rb"), "sha256").hexdigest()
                for f in sorted(files)
            ],
        ),
    )


if __name__ == "__main__":
    measure(sys.argv[1])
