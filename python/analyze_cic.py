from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt

from cic_reference import CICParams, cic_decimator_int
from cic_config_from_header import read_cic_config


def cic_theoretical_mag(
    freq_hz: np.ndarray, N: int, R: int, M: int, fs_in: float
) -> np.ndarray:
    """Normalized-to-DC theoretical CIC magnitude for baseband frequencies."""
    omega = 2.0 * np.pi * freq_hz / fs_in
    num = np.sin(omega * (R * M) / 2.0)
    den = np.sin(omega / 2.0)

    mag = np.empty_like(freq_hz, dtype=np.float64)
    eps = 1e-20
    small = np.abs(den) < eps
    mag[~small] = np.abs(num[~small] / den[~small]) ** N
    mag[small] = float((R * M) ** N)

    mag /= float((R * M) ** N)  # normalize DC to 1
    return mag


def estimate_sine_amp(y: np.ndarray, fs: float, f: float, discard: int = 200) -> float:
    """
    Estimate sinusoid amplitude in y via least-squares projection onto sin/cos.
    Returns amplitude in same units as y.
    """
    y2 = y[discard:]
    n = np.arange(len(y2), dtype=np.float64)
    w = 2.0 * np.pi * f / fs

    s = np.sin(w * n)
    c = np.cos(w * n)

    # Solve y ≈ a*s + b*c with simple orthogonal projection
    a = np.dot(y2, s) / np.dot(s, s)
    b = np.dot(y2, c) / np.dot(c, c)

    A = math.sqrt(a * a + b * b)
    return A


def main() -> None:
    repo = Path(__file__).resolve().parents[1]
    docs = repo / "docs"
    docs.mkdir(parents=True, exist_ok=True)

    # --- Load CIC config from header ---
    config = read_cic_config()
    N = config["N"]
    R = config["R"]
    M = config["M"]
    WORD_BITS = config["WORD_BITS"]

    fs_out = 200.0  # Output sample rate in Hz
    fs_in = fs_out * R  # Input sample rate in Hz
    f_nyq = fs_out / 2.0  # Output Nyquist frequency in Hz

    print("CIC Configuration:")
    print(f"Fs_in      : {fs_in:.1f} Hz")
    print(f"Fs_out     : {fs_out:.1f} Hz")
    print(f"N, R, M    : {N}, {R}, {M}")
    print(f"Word width : {WORD_BITS} bits")

    p = CICParams(N=N, R=R, M=M, word_bits=WORD_BITS)

    # --- Sweep config ---
    dur_s = 6.0
    n_in = int(fs_in * dur_s)

    amp_in = 120  # 10-bit safe
    discard_out = 300  # output samples to discard as transient

    freqs = np.linspace(0.5, 0.995 * f_nyq, 200)

    gains = np.zeros_like(freqs, dtype=np.float64)

    # --- Perform sine sweep ---
    print("Measuring CIC magnitude response via sine sweep...")
    for k, f in enumerate(freqs):
        print(f"\rFrequency: {f:.1f} Hz ({k+1}/{len(freqs)})", end="", flush=True)

        n = np.arange(n_in, dtype=np.float64)
        x = amp_in * np.sin(2.0 * np.pi * f * n / fs_in)
        xq = np.clip(np.round(x), -512, 511).astype(np.int32)
        raw10 = (xq & 0x03FF).astype(np.uint16).tolist()

        y_list = cic_decimator_int(raw10, p)
        y = np.asarray(y_list, dtype=np.int64).astype(np.float64)

        A_out = estimate_sine_amp(y, fs_out, f, discard=discard_out)
        gains[k] = A_out / float(amp_in)
    print("")

    # --- Normalize measured magnitude response to DC (or to lowest-frequency point) ---
    gains_norm = gains / gains[0]
    gains_db = 20.0 * np.log10(np.maximum(gains_norm, 1e-20))

    # --- Theoretical magnitude response ---
    th = cic_theoretical_mag(freqs, N=N, R=R, M=M, fs_in=fs_in)
    th_db = 20.0 * np.log10(np.maximum(th, 1e-20))

    # --- -3 dB bandwidth estimate (measured) ---
    below = np.where(gains_db <= -3.0)[0]
    bw_hz = freqs[below[0]] if len(below) else float("nan")

    # --- -3 dB bandwidth estimate (theory) ---
    below_th = np.where(th_db <= -3.0)[0]
    bw_th_hz = freqs[below_th[0]] if len(below_th) else float("nan")

    print("Generating magnitude response plot..")

    # --- Plot ---
    plt.figure()
    # Measured magnitude response
    plt.plot(freqs, gains_db, label="Measured response", color="black", linewidth=2)
    # Theoretical magnitude response
    plt.plot(
        freqs,
        th_db,
        label="Theoretical response",
        linestyle=(0, (3, 5)),
        linewidth=2,
        color="orangered",
    )

    # Axes limits
    plt.xlim(0.0, f_nyq)
    plt.ylim(-12, 0.5)
    plt.yticks([-12, -9, -6, -3, 0])

    # Vertical BW markers
    if (
        (not math.isnan(bw_hz))
        and (not math.isnan(bw_th_hz))
        and abs(bw_hz - bw_th_hz) < 0.2
    ):
        plt.axvline(
            bw_hz,
            linewidth=1.2,
            linestyle=(0, (2, 6)),
            alpha=0.8,
            color="black",
            label=f"-3 dB BW ≈ {bw_hz:.1f} Hz",
        )
    else:
        if not math.isnan(bw_hz):
            plt.axvline(
                bw_hz,
                linewidth=1.2,
                linestyle=(0, (2, 6)),
                alpha=0.8,
                color="black",
                label=f"Measured -3 dB BW ≈ {bw_hz:.1f} Hz",
            )
        if not math.isnan(bw_th_hz):
            plt.axvline(
                bw_th_hz,
                linewidth=1.2,
                linestyle=(4, (2, 6)),
                alpha=0.8,
                color="gray",
                label=f"Theoretical -3 dB BW ≈ {bw_th_hz:.1f} Hz",
            )

    plt.xlabel("Frequency (Hz)")
    plt.ylabel("Magnitude (dB)")
    plt.title(
        f"CIC Magnitude Response (Fs_in={fs_in:.0f} Hz → Fs_out={fs_out:.0f} Hz, N={N}, R={R}, M={M})"
    )
    plt.grid(True)
    plt.legend(loc="lower left")

    out_path = docs / "magnitude_response_sinesweep_norm.png"
    plt.savefig(out_path, dpi=160, bbox_inches="tight")
    plt.close()

    print(f"Saved magnitude response: {out_path}")


if __name__ == "__main__":
    main()
