"""Imported by run_gazette_fix.py: when a page hits the output-token cap
(finish_reason == "length", i.e. a repetition loop), regenerate that page once
with a vLLM repetition_penalty. Normal pages are untouched."""
import os
from openai.resources.chat.completions import Completions

TIMEOUT = float(os.environ.get("GAZ_REQ_TIMEOUT", "600"))
PENALTY = float(os.environ.get("GAZ_REP_PENALTY", "1.1"))
_orig = Completions.create

def _create(self, *a, **kw):
    kw.setdefault("timeout", TIMEOUT)  # long table pages take >10 min on a shared MIG slice
    c = _orig(self, *a, **kw)
    try:
        if c.choices[0].finish_reason == "length":
            print(f"[fix] page hit cap ({c.usage.completion_tokens} tok); retry with repetition_penalty={PENALTY}", flush=True)
            kw2 = dict(kw); eb = dict(kw2.get("extra_body") or {}); eb["repetition_penalty"] = PENALTY
            kw2["extra_body"] = eb; kw2["temperature"] = 0.0
            c2 = _orig(self, *a, **kw2)
            print(f"[fix]   -> {c2.usage.completion_tokens} tok, finish={c2.choices[0].finish_reason}", flush=True)
            if c2.choices[0].finish_reason != "length" or c2.usage.completion_tokens < c.usage.completion_tokens:
                return c2
    except Exception as e:
        print(f"[fix] retry failed: {e!r}", flush=True)
    return c

Completions.create = _create
