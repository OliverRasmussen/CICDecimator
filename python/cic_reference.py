from __future__ import annotations

from dataclasses import dataclass
from typing import List, Iterable


def sign_extend(value: int, bits: int) -> int:
    """Interpret value as signed two's complement with given bit width."""
    sign = 1 << (bits - 1)
    mask = (1 << bits) - 1
    value &= mask
    return (value ^ sign) - sign


def wrap_signed(x: int, bits: int) -> int:
    """Wrap an integer into signed two's complement range for 'bits'."""
    mask = (1 << bits) - 1
    x &= mask
    return sign_extend(x, bits)


def sign_extend_10(raw10: int) -> int:
    """raw10 is lower 10 bits containing signed 10-bit two's complement."""
    raw10 &= 0x3FF
    return sign_extend(raw10, 10)


@dataclass
class CICParams:
    N: int
    R: int
    M: int
    word_bits: int


def cic_decimator_int(raw10_samples: Iterable[int], p: CICParams) -> List[int]:
    """
    Bit-accurate CIC decimator reference.
    Input: raw10 samples (0..1023) representing signed 10-bit two's complement.
    Output: signed p.word_bits values (Python ints) after decimation.
    """
    N, R, M, B = p.N, p.R, p.M, p.word_bits

    integrators = [0] * N
    comb_delay = [[0] * M for _ in range(N)]
    out: List[int] = []

    decim_ctr = 0

    for raw10 in raw10_samples:
        # input conversion: 10-bit signed -> word_bits signed, wrapped
        x = sign_extend_10(raw10)
        x = wrap_signed(x, B)

        # ----- integrators @ Fs -----
        integrators[0] = wrap_signed(integrators[0] + x, B)
        for s in range(1, N):
            integrators[s] = wrap_signed(integrators[s] + integrators[s - 1], B)

        # ----- decimate -----
        decim_ctr += 1
        if decim_ctr < R:
            continue
        decim_ctr = 0

        # ----- combs @ Fs/R -----
        y = integrators[N - 1]
        y = wrap_signed(y, B)

        for stage in range(N):
            delayed = comb_delay[stage][M - 1]

            # shift delay line
            for i in range(M - 1, 0, -1):
                comb_delay[stage][i] = comb_delay[stage][i - 1]

            comb_delay[stage][0] = y
            y = wrap_signed(y - delayed, B)

        out.append(y)

    return out
