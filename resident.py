"""Resident English TinyASR. Mirror tiny.c but keep weights across files."""

import ctypes as c
import json

import numpy as np


class Resident:
    def __init__(self):
        lib = self.lib = c.CDLL("work/tinyresident.dylib")
        ptr, buf, size = c.c_void_p, c.c_char_p, c.c_size_t

        def bind(name, res, *args):
            f = getattr(lib, "tinyasr_" + name)
            f.argtypes = args
            f.restype = res

        bind("load_file", ptr, buf, buf, buf, size)
        bind("free", None, ptr)
        bind("set_threads", None, ptr, c.c_uint32)
        bind("file_new", ptr, ptr, buf, c.c_uint32, buf, size)
        bind("file_push", None, ptr, ptr, size)
        bind("file_finish", None, ptr)
        bind("file_next", buf, ptr)
        bind("file_free", None, ptr)
        self.err = c.create_string_buffer(512)
        self.m = lib.tinyasr_load_file(
            b"work/english.tzf", b"work/vad.onnx", self.err, len(self.err)
        )
        if not self.m:
            raise RuntimeError(self.err.value)
        lib.tinyasr_set_threads(self.m, 4)
        self.trace = []

    def run(self, x, seed):
        lib = self.lib
        f = lib.tinyasr_file_new(self.m, b"en", 4, self.err, len(self.err))
        if not f:
            raise RuntimeError(self.err.value)
        out = []

        def drain():
            while data := lib.tinyasr_file_next(f):
                a = json.loads(data)
                if a:
                    out.append((a[0]["start"], " ".join(y["text"] for y in a)))

        try:
            for start in range(0, len(x), 16000):
                b = np.ascontiguousarray(x[start : start + 16000], dtype=np.float32)
                lib.tinyasr_file_push(f, b.ctypes.data, len(b))
                drain()
            lib.tinyasr_file_finish(f)
            drain()
            return out
        finally:
            lib.tinyasr_file_free(f)

    def close(self):
        if self.m:
            self.lib.tinyasr_free(self.m)
        self.m = None
