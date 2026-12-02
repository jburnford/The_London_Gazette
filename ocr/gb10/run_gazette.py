"""Run Chandra 2 over the London Gazette PDFs, headers/footers included.

Processes several PDFs concurrently against a local vLLM server so the GPU
stays busy (most issues are only 2-4 pages). Resumable: a file is considered
done when its <stem>_metadata.json exists (written last by save_merged_output).

Usage: venv/bin/python run_gazette.py [--file-workers 8] [--limit N] [--start N]
"""
import argparse
import faulthandler
import json
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from chandra.input import load_file
from chandra.model import InferenceManager
from chandra.model.schema import BatchInputItem
from chandra.scripts.cli import save_merged_output

PDF_DIR = Path("/mnt/data/gazette/pdfs")
OUT_DIR = Path("/mnt/data/gazette/chandra2")
LOG_DIR = Path("/mnt/data/gazette/chandra2_logs")
PAGE_BATCH = 32

model = InferenceManager(method="vllm")
# pypdfium2 is not thread-safe; render PDFs one at a time
PDF_LOCK = threading.Lock()


def is_done(pdf: Path) -> bool:
    return (OUT_DIR / pdf.stem / f"{pdf.stem}_metadata.json").exists()


def process(pdf: Path):
    t0 = time.time()
    with PDF_LOCK:
        images = load_file(str(pdf), {})
    results = []
    for i in range(0, len(images), PAGE_BATCH):
        batch = [BatchInputItem(image=img, prompt_type="ocr_layout")
                 for img in images[i:i + PAGE_BATCH]]
        results.extend(model.generate(batch, include_images=True,
                                      include_headers_footers=True,
                                      max_workers=len(batch)))
    page_errors = [n for n, r in enumerate(results) if r.error]
    save_merged_output(OUT_DIR, pdf.name, results, save_images=True, save_html=True)
    return len(results), page_errors, time.time() - t0


def main():
    faulthandler.enable()
    ap = argparse.ArgumentParser()
    ap.add_argument("--file-workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--start", type=int, default=0, help="skip issues numbered below this")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    pdfs = sorted(PDF_DIR.glob("gazette_*.pdf"))
    pdfs = [p for p in pdfs if int(p.stem.split("_")[1]) >= args.start and not is_done(p)]
    if args.limit:
        pdfs = pdfs[:args.limit]
    print(f"{len(pdfs)} PDFs to process", flush=True)

    fail_log = open(LOG_DIR / "failures.jsonl", "a")
    page_err_log = open(LOG_DIR / "page_errors.jsonl", "a")
    t_start, n_files, n_pages = time.time(), 0, 0
    with ThreadPoolExecutor(args.file_workers) as ex:
        futs = {ex.submit(process, p): p for p in pdfs}
        for fut in as_completed(futs):
            pdf = futs[fut]
            try:
                pages, errs, dt = fut.result()
                n_files += 1
                n_pages += pages
                if errs:
                    page_err_log.write(json.dumps({"file": pdf.name, "pages": errs}) + "\n")
                    page_err_log.flush()
                rate = n_pages / (time.time() - t_start)
                print(f"[{n_files}/{len(pdfs)}] {pdf.name}: {pages}p in {dt:.0f}s"
                      f"{' ERR pages ' + str(errs) if errs else ''} | {rate:.2f} pages/s",
                      flush=True)
            except Exception as e:
                fail_log.write(json.dumps({"file": pdf.name, "error": repr(e),
                                           "tb": traceback.format_exc()}) + "\n")
                fail_log.flush()
                print(f"FAIL {pdf.name}: {e!r}", file=sys.stderr, flush=True)
    print(f"Done: {n_files} files, {n_pages} pages in {(time.time()-t_start)/3600:.2f}h")


if __name__ == "__main__":
    main()
