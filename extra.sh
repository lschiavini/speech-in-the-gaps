set -eu
cd work
for m in moonshine-base-en-int8 nemo-parakeet_tdt_transducer_110m-en-36000-int8; do
 name=sherpa-onnx-$m
 curl -fsSL --retry 3 "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/$name.tar.bz2" -o "$name.tar.bz2"
 if [[ "$m" == moonshine* ]]; then hash=21870cecaa2e44e4e2bf63e02d1072bed183ccd10284871353bd9d24dad14e5e; else hash=f628312e9fdf8686374cb01a69425c41732529d540860311f16f37cbc32cfe9b; fi
 echo "$hash  $name.tar.bz2" | shasum -a 256 -c -
 tar -xjf "$name.tar.bz2"
done
