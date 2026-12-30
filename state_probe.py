"""Diagnostic control for compiled randomness. No change to the installed sampler."""

import mlx.core as mx
from mlx_whisper.decoding import categorical
import json


def draw(logits, t):
    return mx.random.categorical(logits / t)


def probe(fn):
    x = mx.zeros((16, 64))
    data = []
    for seed in [11, 12, 13, 14, 11]:
        mx.random.seed(seed)
        data.append(fn(x, 0.8).tolist())
    return data


if __name__ == "__main__":
    specific = mx.compile(draw, inputs=mx.random.state, outputs=mx.random.state)
    print(
        json.dumps(
            dict(
                seeds=[11, 12, 13, 14, 11],
                stock=probe(categorical),
                uncompiled=probe(draw),
                explicit_state=probe(specific),
            )
        )
    )
