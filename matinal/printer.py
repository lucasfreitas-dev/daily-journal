"""Send the PDF to a CUPS queue (driverless IPP Everywhere queue pointing at the HP 584)."""

import logging
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)


def print_pdf(pdf: Path, queue: str, title: str) -> str:
    cmd = ["lp", "-d", queue, "-t", title, "-o", "media=A4", "-o", "fit-to-page", str(pdf)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(f"lp failed: {proc.stderr.strip() or proc.stdout.strip()}")
    log.info("sent to printer: %s", proc.stdout.strip())
    return proc.stdout.strip()
