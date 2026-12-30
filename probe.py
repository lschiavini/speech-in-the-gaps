import mlx.core as mx
from mlx_whisper.decoding import categorical
import json

x = mx.zeros((16, 64))


def test(fn):
    out = []
    for s in [11, 12, 13, 14, 11]:
        mx.random.seed(s)
        out.append(fn(x, 0.8).tolist())
    return out


a = test(categorical)
b = test(lambda x, t: mx.random.categorical(x / t))
print(json.dumps(dict(seeds=[11, 12, 13, 14, 11], stock=a, uncompiled=b)))
