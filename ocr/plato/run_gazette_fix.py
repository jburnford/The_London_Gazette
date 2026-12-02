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

import fix_patch  # noqa: F401  (repetition-penalty retry on capped pages)
from chandra.input import load_file
from chandra.model import InferenceManager
from chandra.model.schema import BatchInputItem
from chandra.scripts.cli import save_merged_output

import os
PDF_DIR = Path(os.environ.get("GAZ_PDF_DIR", "/mnt/data/gazette/pdfs"))
OUT_DIR = Path(os.environ.get("GAZ_OUT_DIR", "/mnt/data/gazette/chandra2"))
LOG_DIR = Path(os.environ.get("GAZ_LOG_DIR", "/mnt/data/gazette/chandra2_logs"))
DONE_MARKER = PDF_DIR / "TRANSFER_DONE"
PAGE_BATCH = 32

import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor
model = None  # created in main() so spawned render workers don't build it


def _render(path, page_range=None):
    # runs in a separate process: isolates pypdfium2 (old 4.x on Plato is not
    # thread-safe and crashed the driver); pickling returns independent copies
    cfg = {"page_range": page_range} if page_range else {}
    return [im.copy() for im in load_file(path, cfg)]


def _num_pages(path):
    # pdfinfo subprocess: cheap and keeps pdfium out of the threads
    import re, subprocess
    try:
        out = subprocess.run(["pdfinfo", path], capture_output=True, text=True, timeout=120).stdout
        m = re.search(r"^Pages:\s+(\d+)", out, re.M)
        return int(m.group(1)) if m else None
    except Exception:
        return None


RENDER_POOL = None
# pypdfium2 is not thread-safe; render PDFs one at a time
PDF_LOCK = threading.Lock()
FAILED = set()
FORCE = False


def is_done(pdf: Path) -> bool:
    return (OUT_DIR / pdf.stem / f"{pdf.stem}_metadata.json").exists()


def process(pdf: Path):
    t0 = time.time()
    if not FORCE and is_done(pdf):  # another job (up/down split) finished it after our scan
        return 0, [], 0.0
    # render + OCR in PAGE_BATCH chunks so huge supplements (300-2000 pages)
    # never hold all page images in RAM at once (OOM loop on 2026-11-13)
    n = _num_pages(str(pdf))
    ranges = [None] if not n else [f"{i}-{min(i + PAGE_BATCH, n) - 1}"
                                   for i in range(0, n, PAGE_BATCH)]
    results = []
    for rng in ranges:
        images = RENDER_POOL.submit(_render, str(pdf), rng).result()
        for i in range(0, len(images), PAGE_BATCH):
            batch = [BatchInputItem(image=img, prompt_type="ocr_layout")
                     for img in images[i:i + PAGE_BATCH]]
            results.extend(model.generate(batch, include_images=True,
                                          include_headers_footers=True,
                                          max_workers=len(batch)))
        del images
    page_errors = [n for n, r in enumerate(results) if r.error]
    save_merged_output(OUT_DIR, pdf.name, results, save_images=True, save_html=True)
    return len(results), page_errors, time.time() - t0


def main():
    global model, RENDER_POOL
    faulthandler.enable()
    model = InferenceManager(method="vllm")
    RENDER_POOL = ProcessPoolExecutor(int(os.environ.get("GAZ_RENDER_PROCS", "4")),
                                      mp_context=mp.get_context("spawn"),
                                      max_tasks_per_child=50)
    ap = argparse.ArgumentParser()
    ap.add_argument("--file-workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--start", type=int, default=0, help="skip issues numbered below this")
    ap.add_argument("--end", type=int, default=10**9, help="skip issues numbered at/above this")
    ap.add_argument("--descending", action="store_true", help="process highest issues first")
    ap.add_argument("--issues", default=None, help="file with one PDF filename per line; only these, redone even if done")
    ap.add_argument("--rescan", action="store_true",
                    help="keep rescanning PDF_DIR for new files until TRANSFER_DONE marker exists")
    args = ap.parse_args()
    global FORCE
    FORCE = False  # OUT_DIR is chandra2_fix, so is_done() already means done in this fix-up run; resubmits resume
    while True:
        transfer_done = DONE_MARKER.exists()
        n = run_pass(args)
        if not args.rescan or (transfer_done and n == 0):
            break
        if n == 0:
            time.sleep(120)


def run_pass(args):

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    if args.issues:
        want = [l.strip() for l in open(args.issues) if l.strip()]
        pdfs = [PDF_DIR / w for w in want if (PDF_DIR / w).exists() and w not in FAILED and w not in DONE_THIS_RUN and not is_done(PDF_DIR / w)]
        print(f"{len(pdfs)} PDFs to process", flush=True)
        return _run(args, pdfs)
    pdfs = sorted(PDF_DIR.glob("gazette_*.pdf"))
    pdfs = [p for p in pdfs if args.start <= int(p.stem.split("_")[1]) < args.end
            and not is_done(p) and p.name not in FAILED]
    if args.descending:
        pdfs.reverse()
    if args.limit:
        pdfs = pdfs[:args.limit]
    print(f"{len(pdfs)} PDFs to process", flush=True)
    return _run(args, pdfs)


DONE_THIS_RUN = set()


def _run(args, pdfs):
    fail_log = open(LOG_DIR / "failures.jsonl", "a")
    page_err_log = open(LOG_DIR / "page_errors.jsonl", "a")
    t_start, n_files, n_pages = time.time(), 0, 0
    with ThreadPoolExecutor(args.file_workers) as ex:
        futs = {ex.submit(process, p): p for p in pdfs}
        for fut in as_completed(futs):
            pdf = futs[fut]
            try:
                pages, errs, dt = fut.result()
                DONE_THIS_RUN.add(pdf.name)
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
                FAILED.add(pdf.name)
                print(f"FAIL {pdf.name}: {e!r}", file=sys.stderr, flush=True)
    print(f"Pass done: {n_files} files, {n_pages} pages in {(time.time()-t_start)/3600:.2f}h", flush=True)
    return len(pdfs)


if __name__ == "__main__":
    main()
