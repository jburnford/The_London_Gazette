# OCR

Every issue was transcribed with [Chandra 2](https://huggingface.co/datalab-to/chandra-ocr-2), served by vLLM,
with running headers and footers kept. The output for each issue is
`chandra2/<stem>/<stem>.md`, `.html` and `<stem>_metadata.json` (per-page token counts). A file counts as done when
its metadata file exists, so every driver can be stopped and restarted.

## gb10/

`run_gazette.py` is the driver used on an NVIDIA GB10 workstation from 16 October to 6 November 2026, working
upward from issue 1 (to about issue 9471). It ran as a systemd user service against a local vLLM server.
pypdfium2 is not thread-safe, so PDFs are rendered under a lock.

## plato/

These are the Slurm jobs that finished the corpus on the University of Saskatchewan's Plato cluster (A100 80 GB,
plus a 3g.40gb MIG slice), using a vLLM v0.17 Apptainer image.

| Script | Purpose |
|---|---|
| `run_gazette_plato.py` | Driver. `--start/--end` set the issue range and `--descending` reverses the order. Pages are rendered in spawned subprocesses, because pypdfium2 crashes in threads there. Large supplements are rendered and OCR'd in 32-page chunks, because whole-PDF rendering ran out of memory. |
| `gazette_plato.sh`, `gazette_plato_up.sh`, `gazette_plato_mig.sh` | The three main jobs: downward from 42230, upward, and the MIG slice. Each queues its own 24-hour successor and cancels it when its range is finished. |
| `run_gazette_fix.py`, `fix_patch.py` | Redo the listed issues (`--issues FILE`). `fix_patch.py` retries a page that hits the output-token cap with `repetition_penalty` 1.1, and sets the request timeout from `GAZ_REQ_TIMEOUT`. |
| `gazette_fix.sh`, `gazette_fix2.sh`, `gazette_fix3.sh` | Three passes over pages that hit the cap. Pass 2 raised the cap to 28,000 tokens, and pass 3 raised the timeout to 3,600 s. |

Paths (`/datastore/...`, `$HOME/projects/...`) and the Slurm account are specific to Plato. Change them before
use elsewhere.

## Known defects

- 25 pages in 21 issues still end at an output limit. Most are dense numeric tables from the 1820s; the
  others are issue 19479 and some supplements in the 23000s. Raising the cap made the repetition loops longer
  instead of fixing them.
- About 1% of pages are near-empty. Most of these really are blank.
- Chandra's text agrees with the PDF text layers at a median word overlap of 0.88–0.93.
