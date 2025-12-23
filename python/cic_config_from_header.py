from __future__ import annotations

import re
from pathlib import Path


def read_cic_config() -> dict:
    repo = Path(__file__).resolve().parents[1]
    hdr = repo / "src" / "cic_config.h"
    text = hdr.read_text()

    def get(name: str) -> int:
        m = re.search(rf"^\s*#\s*define\s+{name}\s+([0-9]+)\b", text, re.MULTILINE)
        if not m:
            raise RuntimeError(f"Missing #define {name} in {hdr}")
        return int(m.group(1))

    return {
        "N": get("CIC_N"),
        "R": get("CIC_R"),
        "M": get("CIC_M"),
        "WORD_BITS": get("CIC_WORD_BITS"),
    }
