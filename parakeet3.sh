set -eu
cd work
name=sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8
curl -fLsS --retry 3 "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/$name.tar.bz2" -o "$name.tar.bz2"
echo "45894326b0394a80b928be7f80dad937e94275acd0ebbd8de356c95f4d539f9d  $name.tar.bz2" | shasum -a 256 -c -
tar -xjf "$name.tar.bz2"
