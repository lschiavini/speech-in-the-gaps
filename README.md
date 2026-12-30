# Speech in the Gaps

What can a speech recognizer hear in 5.18 seconds without speech? This is an Apple Silicon study of seven local pipelines. It follows [a first comparison](https://github.com/lschiavini/tinyasr-vs-whisper) on the 2005 Stanford commencement address.

Experiments are running. The final tables will distinguish warm replay, independent processes and a modified sampling control. The setup downloads the audio and reference from their publishers. No speech recordings or complete transcripts are distributed.

## Run on an Apple Silicon Mac

Install the Xcode command line tools and Homebrew, then run

```sh
brew install ffmpeg rust uv
git clone https://github.com/lschiavini/speech-in-the-gaps.git
cd speech-in-the-gaps
make setup
make test smoke
```

Allow about 20 GB free for dependencies, model caches and datasets. Use a fresh checkout. The suite writes local transcripts to `work/` and metrics to `results/`. The published evidence lives separately in `evidence/`.
