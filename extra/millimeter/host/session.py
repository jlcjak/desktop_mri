"""Acquisition and exact offline replay of mm-2 raw frames, including a short pilot."""

from __future__ import annotations
from dataclasses import dataclass, asdict
from pathlib import Path
import time
import struct
import json
import shutil
import hashlib
import numpy as np
from encoding import Plan, Cal, ADC, PRE, POST
from train import Console, Train, InstrumentError, decode
from combine import assemble, reduce_train
from integrity import reference, bracket

# Magic then index, frame number, MCU micros modulo 2^32, peak, CRC32,
# motor counter, byte count. Followed by h/j/i, pair, phase, carrier, width,
# tau, signed T/A, echoes and kind. Payload is uint8 ADC codes.
HEADER = struct.Struct("<4s7I12i")
KINDS = {"begin": 0, "point": 1, "end": 2, "probe": 3}
SCHEMA = "mm-2.0"


def save_json(file, data):
    temp = file.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    temp.replace(file)


def digest(file):
    sha = hashlib.sha256()
    with file.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


@dataclass(frozen=True)
class Job:
    plan: Plan
    cal: Cal
    hz: int
    width: int
    takeup: int = 0
    period: int = 2700
    pilot: int = 0

    def validate(self):
        if not (
            type(self.takeup) is int
            and 0 <= self.takeup <= 512
            and type(self.period) is int
            and 1800 <= self.period <= 8000
        ):
            raise ValueError("Check start take-up or step period")
        if type(self.pilot) is not int or (self.pilot and not 4 <= self.pilot <= 1024):
            raise ValueError("Invalid pilot pair count")
        p = self.plan
        if (self.pilot or p.angles == 1) and self.takeup:
            raise ValueError("No movement for fixed views or a pilot")
        p.pulses(self.cal)
        Train(self.hz, self.width, p.tau, 0, 0, 0, p.echoes).command()
        return self

    @property
    def frames(self):
        return 2 * self.pilot if self.pilot else self.plan.shots

    @property
    def size(self):
        return self.frames * ((PRE + POST) * ADC * self.plan.echoes + HEADER.size)

    def points(self):
        p = self.plan
        if self.pilot:
            yield 0, p.nz // 2, p.nr // 2, 0, 0, 0, self.pilot, "probe"
        else:
            yield from p.order(self.cal)

    @classmethod
    def load(cls, o):
        d = o.copy()
        return cls(Plan(**d.pop("plan")), Cal(**d.pop("cal")), **d).validate()


def suffix(s, h, j, i, b, role):
    return h, j, i, b, s.phase, s.hz, s.width, s.tau, s.t, s.a, s.echoes, KINDS[role]


class Recorder:
    """Live wire or test double. One commanded pose per view. No automatic port selection."""

    def __init__(self, job, device, handle):
        self.dev = device
        self.f = handle
        self.job = job
        self.n = 0
        self.pos = 0
        self.deadline = 0
        self.maxpeak = 0
        self.t0 = time.monotonic()

    def view(self, pos):
        delta = pos - self.pos
        if delta:
            self.dev.move(delta, self.job.period)
            self.pos = pos
        # Allow oil to settle and recover before every view, including the first.
        self.dev.off()
        time.sleep(5.0)

    def next(self, s, h, j, i, b, role):
        time.sleep(max(0, self.deadline - time.monotonic()))
        self.deadline = time.monotonic() + self.job.plan.tr
        r = self.dev.train(s)
        self.f.write(
            HEADER.pack(
                b"MM02",
                self.n,
                r.number,
                r.stamp,
                r.peak,
                r.crc,
                self.dev.status["half_steps"],
                s.n,
                *suffix(s, h, j, i, b, role),
            )
        )
        self.f.write(r.samples)
        self.n += 1
        return r

    def end(self):
        self.dev.off()
        self.f.flush()


class Reader:
    def __init__(self, job, handle, initial):
        self.job = job
        self.f = handle
        self.initial = initial
        self.prev = None
        self.n = 0

    def view(self, pos):
        self.pos = pos

    def next(self, s, h, j, i, b, role):
        row = self.f.read(HEADER.size)
        if len(row) != HEADER.size:
            raise InstrumentError("Short metadata record")
        magic, n, num, stamp, peak, crc, step, size, *values = HEADER.unpack(row)
        if (
            magic != b"MM02"
            or self.n != n
            or size != s.n
            or tuple(values) != suffix(s, h, j, i, b, role)
            or step != (self.initial + self.pos) & 0xFFFFFFFF
        ):
            raise InstrumentError(f"Unexpected frame or motion metadata at {self.n}")
        out = decode(s, num, peak, stamp, crc, self.f.read(s.n), self.prev)
        self.prev = num
        self.n += 1
        return out

    def end(self):
        if self.f.read(1):
            raise InstrumentError("Trailing data")


def reduce_run(source, progress=None):
    """Same operations in capture and replay. No images from partial acquisitions."""
    job = source.job.validate()
    p = job.plan
    shape = (1, 1, p.echoes) if job.pilot else (p.angles, p.nz * p.nr + 1, p.echoes)
    data = np.zeros(shape, dtype=complex)
    first = data.copy()
    second = data.copy()
    # Estimate scatter separately per point, including echo-to-echo correlations.
    variance = np.zeros(shape[:-1])
    common = np.zeros(shape[:-1], dtype=complex)
    refshots = []
    references = []
    deltas = []
    intervals = []
    peak = 0
    clipped = 0.0
    ref_rows = []
    for h, j, i, t, a, pos, n, role in job.points():
        fixed = role != "point"
        if role in ("begin", "probe"):
            q = 0
            source.view(pos + job.takeup)
            prior = None
        rows = []
        for b in range(n):
            pair = []
            for phase in (0, 2):
                s = Train(job.hz, job.width, p.tau, t, a, phase, p.echoes)
                r = source.next(s, h, j, i, b, role)
                if prior is not None:
                    dt = (r.stamp - prior) & 0xFFFFFFFF
                    if not 249999 <= dt <= int((p.tr + 4.0) * 1e6):
                        raise InstrumentError("Unexpected shot interval")
                    intervals.append(dt)
                prior = r.stamp
                peak = max(peak, r.peak)
                clipped = max(clipped, r.clipped)
                pair.append(r.triplet() if fixed else r.measure())
            rows.append(pair)
        raw = np.array(rows)
        if fixed:
            refshots.append(raw)
            ref_rows.append((h, q))
            info = reference(raw, p)
            references.append(info)
            if role != "probe" and info["flags"]:
                raise InstrumentError(f"Untrusted {role} reference in view {h + 1}: {info}")
            if role == "end":
                d = bracket(*references[-2:])
                deltas.append(d)
                if d["flags"]:
                    raise InstrumentError(f"Reference moved in view {h + 1}: {d}")
            raw = raw[:, :, 2]
        diff = 0.5 * (raw[:, 0] - raw[:, 1])
        summ = 0.5 * (raw[:, 0] + raw[:, 1])
        data[h, q] = diff.mean(axis=0)
        first[h, q] = diff[::2].mean(axis=0)
        second[h, q] = diff[1::2].mean(axis=0)
        common[h, q] = reduce_train(summ, p).mean()
        variance[h, q] = reduce_train(diff, p).var(ddof=1) / (2 * n)
        q += 1
        if progress:
            progress(source.n, job.frames, h, pos)
    source.end()
    if source.n != job.frames or q != shape[1]:
        raise InstrumentError("Measurement count mismatch")
    times = np.array(intervals) * 1e-6
    median = float(np.median(times))
    stats = dict(
        frames=source.n,
        max_detector=int(peak),
        worst_clipped_fraction=float(clipped),
        frame_interval_q05_50_95_max_s=np.percentile(times, [5, 50, 95, 100]).tolist(),
        mean_interval_s=float(np.mean(times)),
        start_to_start_schedule_s=p.tr,
        projected_full_scan_minutes=(p.shots * times.mean() + 5 * p.angles) / 60,
        references=references,
        changes=deltas,
        flags=[],
    )
    if not job.pilot and (median > p.tr * 1.12 or np.percentile(times, 95) > 1.2 * median):
        stats["flags"].append("repetition rate differs from the planned model")
    if not job.pilot and np.any(variance <= 1e-15):
        stats["flags"].append("repeat variance is too low")
    arrays = dict(
        train=data,
        odd=first,
        even=second,
        reference=np.stack(refshots),
        ref_index=np.array(ref_rows),
        pair_mean_variance=variance,
        common=common,
    )
    if not job.pilot:
        arrays["kspace"] = assemble(data, p, job.cal)
    return stats, arrays


def capture(job, folder, port, *, covered=False, link=None, progress=None):
    job.validate()
    if not port or not covered:
        raise ValueError("Choose the exact port and confirm the guard before powered operation")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    if shutil.disk_usage(folder).free < job.size + max(256 * 1024**2, job.size // 20):
        raise OSError("Too little free space for the raw run")
    config = dict(
        schema=SCHEMA,
        job=asdict(job),
        origin="hardware" if link is None else "emulated",
        created_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        state="started",
    )
    save_json(folder / "run.json", config)
    try:
        with Console(port, covered=covered, link=link) as dev:
            config.update(initial=dev.status["half_steps"])
            save_json(folder / "run.json", config)
            with (folder / "wire.bin").open("xb") as f:
                rec = Recorder(job, dev, f)
                stats, arrays = reduce_run(rec, progress)
        datafile = folder / "measurements.npz"
        np.savez_compressed(datafile, **arrays)
        statsfile = folder / "quality.json"
        save_json(statsfile, stats)
        if (folder / "wire.bin").stat().st_size != job.size:
            raise InstrumentError("Unexpected raw file size")
        config.update(
            hashes={x.name: digest(x) for x in (folder / "wire.bin", datafile, statsfile)},
            state="captured",
        )
        save_json(folder / "run.json", config)
        return stats, arrays
    except BaseException as e:
        config.update(state="stopped", reason=str(e) or type(e).__name__)
        try:
            save_json(folder / "run.json", config)
        except OSError:
            pass  # Preserve the primary failure if the medium ran out of space.
        raise


def replay(folder, progress=None):
    folder = Path(folder)
    config = json.loads((folder / "run.json").read_text())
    if (
        config["state"] != "captured"
        or config["schema"] != SCHEMA
        or config["origin"] not in ("hardware", "emulated")
    ):
        raise InstrumentError("Incomplete run or unsupported format")
    job = Job.load(config["job"])
    if (folder / "wire.bin").stat().st_size != job.size:
        raise InstrumentError("Raw byte count changed")
    for f in ("wire.bin", "measurements.npz", "quality.json"):
        if digest(folder / f) != config["hashes"][f]:
            raise InstrumentError("File changed: " + f)
    with (folder / "wire.bin").open("rb") as f:
        stats, arrays = reduce_run(Reader(job, f, config["initial"]), progress)
    with np.load(folder / "measurements.npz", allow_pickle=False) as stored:
        if set(stored.files) != set(arrays):
            raise InstrumentError("Result array names differ")
        for k, r in arrays.items():
            if stored[k].shape != r.shape or not np.allclose(
                stored[k], r, rtol=1.0e-8, atol=1.0e-9
            ):
                raise InstrumentError("Replay mismatch: " + k)
    return job, config["origin"], stats, arrays
