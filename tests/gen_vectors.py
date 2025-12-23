from __future__ import annotations

import math
import random
from pathlib import Path


def write_lines(path: Path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(str(int(v)) for v in values) + "\n")


def clamp_10bit_signed(x: int) -> int:
    return max(-512, min(511, x))


def gen_impulse(n: int, amp: int = 1):
    out = [0] * n
    out[0] = clamp_10bit_signed(amp)
    return out


def gen_step(n: int, level: int = 1):
    level = clamp_10bit_signed(level)
    return [level] * n


def gen_sine(n: int, fs: float, f: float, amp: int = 100, phase: float = 0.0):
    amp = clamp_10bit_signed(amp)
    out = []
    for i in range(n):
        x = amp * math.sin(2.0 * math.pi * f * (i / fs) + phase)
        out.append(clamp_10bit_signed(int(round(x))))
    return out


def gen_rand(n: int, seed: int = 1234, lo: int = -512, hi: int = 511):
    rng = random.Random(seed)
    lo = max(-512, lo)
    hi = min(511, hi)
    return [rng.randint(lo, hi) for _ in range(n)]


def main():
    n = 25600  # sample length of vectors
    fs = 1.0  # arbitrary here - sine frequency expressed in cycles/sample if fs=1
    f = 1.0 / 1024.0  # very low frequency (well within passband after decimation)

    # Get path of vectors output directory and create if needed
    repo = Path(__file__).resolve().parents[1]
    out_dir = repo / "tests" / "vectors"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Return if vectors already exist
    if all(
        (out_dir / fname).exists()
        for fname in ["impulse.txt", "step.txt", "sine.txt", "rand.txt"]
    ):
        print(f"Vectors already exist in: {out_dir}")
        return

    write_lines(out_dir / "impulse.txt", gen_impulse(n, amp=1))
    write_lines(out_dir / "step.txt", gen_step(n, level=1))
    write_lines(out_dir / "sine.txt", gen_sine(n, fs=fs, f=f))
    write_lines(out_dir / "rand.txt", gen_rand(n, seed=1337))

    print(f"Wrote vectors to: {out_dir}")
    print(" - impulse.txt")
    print(" - step.txt")
    print(" - sine.txt")
    print(" - rand.txt")


if __name__ == "__main__":
    main()
