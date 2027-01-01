"""Render an exam PDF to page images for reading, plus OCR text for cross-checking.

Usage: python3 render_pages.py "past exams/NCCU_115.pdf" ["past exams/..."]

Writes data/work/<pdf name>/pages/pNN.png (read these) and ocr/pNN.txt + pNN.strips.txt.
NN is the PDF page, not the printed page. Needs Ghostscript (gs); OCR needs macOS with swiftc.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
WORK = ROOT / "data" / "work"
READ_DPI, OCR_DPI = 170, 260


def render(pdf, out, dpi):
    return subprocess.Popen(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pnggray", f"-r{dpi}",
                             f"-sOutputFile={out}/p%02d.png", str(pdf)])


def ocr_binary():
    if sys.platform != "darwin" or not shutil.which("swiftc"):
        return None
    source, binary = Path(__file__).with_name("ocr.swift"), WORK / "ocr"
    if not binary.exists() or binary.stat().st_mtime < source.stat().st_mtime:
        subprocess.run(["swiftc", "-O", str(source), "-o", str(binary)], check=True)
    return binary


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    if not shutil.which("gs"):
        raise SystemExit("Ghostscript (gs) not found")
    WORK.mkdir(parents=True, exist_ok=True)
    binary = ocr_binary()
    for pdf in map(Path, sys.argv[1:]):
        if not pdf.is_file():
            raise SystemExit(f"{pdf} not found")
        folder = WORK / pdf.stem
        for name in ("pages", "ocr"):
            shutil.rmtree(folder / name, ignore_errors=True)
            (folder / name).mkdir(parents=True)
        with tempfile.TemporaryDirectory() as tmp:
            jobs = [render(pdf, folder / "pages", READ_DPI)] + ([render(pdf, tmp, OCR_DPI)] if binary else [])
            if any([job.wait() for job in jobs]):
                raise SystemExit(f"gs failed on {pdf}")
            if binary:
                images = sorted(map(str, Path(tmp).glob("p*.png")))
                subprocess.run([str(binary), str(folder / "ocr"), *images], check=True)
        print(f"{pdf.name}: {len(list((folder / 'pages').glob('*.png')))} pages -> {folder.relative_to(ROOT)}"
              + ("" if binary else " (no OCR: needs macOS with swiftc)"))


if __name__ == "__main__":
    main()
