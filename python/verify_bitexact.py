from __future__ import annotations

import sys
import subprocess
from pathlib import Path
from typing import List

from cic_reference import CICParams, cic_decimator_int
from cic_config_from_header import read_cic_config


def read_int_lines(path: Path) -> List[int]:
    return [int(line.strip()) for line in path.read_text().splitlines() if line.strip()]


def signed10_txt_to_raw10(path: Path) -> List[int]:
    signed = read_int_lines(path)
    # pack into 10-bit two's complement
    return [(x & 0x03FF) for x in signed]


def main() -> None:
    repo = Path(__file__).resolve().parents[1]
    vector_name = sys.argv[1] if len(sys.argv) > 1 else "impulse.txt"
    inp = repo / "tests" / "vectors" / vector_name
    out_c = repo / "tests" / "out_c.txt"

    # --- Run C implementation ---
    c_bin = repo / "build" / "cic_cli"
    subprocess.check_call([str(c_bin), str(inp), str(out_c)], stdout=subprocess.DEVNULL)

    # --- Load CIC config from header ---
    config = read_cic_config()
    p = CICParams(
        N=config["N"],
        R=config["R"],
        M=config["M"],
        word_bits=config["WORD_BITS"],
    )

    # --- Run Python implementation ---
    raw10 = signed10_txt_to_raw10(inp)
    out_py = cic_decimator_int(raw10, p)
    out_c_vals = read_int_lines(out_c)

    # --- Compare output lengths ---
    n = min(len(out_py), len(out_c_vals))
    if len(out_py) != len(out_c_vals):
        print(
            f"Length mismatch: py={len(out_py)} c={len(out_c_vals)} (comparing first {n})"
        )

    mask = (1 << p.word_bits) - 1
    hex_width = p.word_bits // 4

    # --- Check bit-exactness ---
    for i in range(n):
        if out_py[i] != out_c_vals[i]:
            print("FAIL")
            print(f"Vector: {vector_name}")
            print(f"First mismatch at output index {i}")
            print(f"Python: {out_py[i]} (0x{(out_py[i] & mask):0{hex_width}X})")
            print(f"C     : {out_c_vals[i]} (0x{(out_c_vals[i] & mask):0{hex_width}X})")
            return

    print(f"PASS (bit-exact): {vector_name}")


if __name__ == "__main__":
    main()
