"""Host-only interface to the real C planner. Needs a C11 compiler."""

from pathlib import Path
import tempfile
import subprocess
import ctypes as ct
import functools

D = Path(__file__).parent.resolve()


class Shot(ct.Structure):
    _fields_ = [(s, ct.c_int) for s in "mode hz width tau t a phase pre post echoes".split()]


class Plan(ct.Structure):
    _fields_ = (
        [("tx", ct.c_uint32 * 6400), ("gate", ct.c_uint32 * 4081), ("window", ct.c_uint32 * 49)]
        + [
            (s, ct.c_int)
            for s in "rf_words gate_words window_words rx_words centre_us first_sample count duration_us".split()
        ]
        + [("dds_step", ct.c_uint32)]
    )


@functools.lru_cache(maxsize=1)
def library():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "libplans.so"
        shim = path.with_suffix(".c")
        shim.write_text(
            '#include "sequence.h"\n_Static_assert(sizeof(plan_t)=='
            + str(ct.sizeof(Plan))
            + ',"plan layout");\n'
        )
        subprocess.run(
            [
                "cc",
                "-std=c11",
                "-O2",
                "-fPIC",
                "-shared",
                "-I",
                str(D),
                str(shim),
                str(D / "sequence.c"),
                "-o",
                str(path),
            ],
            check=True,
        )
        so = ct.CDLL(str(path))
    so.compile_plan.argtypes = [ct.POINTER(Shot), ct.POINTER(Plan)]
    so.compile_plan.restype = ct.c_bool
    so.frame_check.argtypes = [ct.c_char_p, ct.c_int]
    so.frame_check.restype = ct.c_uint32
    return so


def compile_plan(s):
    p = Plan()
    if not library().compile_plan(ct.byref(s), ct.byref(p)):
        raise ValueError("rejected by firmware")
    return p


def crc(data):
    return int(library().frame_check(data, len(data)))
