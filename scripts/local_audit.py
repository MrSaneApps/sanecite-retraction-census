#!/usr/bin/env python3
"""Run the census chat classifier on released contexts with local Ollama weights."""
import argparse
import gzip
import http.client
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import classify as C
import editions

FORMAT = {
    "type": "object",
    "properties": {
        "stance": {"type": "string", "enum": list(C.STANCE)},
        "use": {"type": "string", "enum": list(C.USE)},
        "quote": {"type": "string"},
    },
    "required": ["stance", "use", "quote"],
}


def ollama(path, body=None):
    conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=180)
    try:
        conn.request("GET" if body is None else "POST", "/api/" + path,
                     json.dumps(body) if body is not None else None,
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"Ollama {path} returned HTTP {response.status}")
        return json.load(response)
    finally:
        conn.close()


def local_digest(model):
    for entry in ollama("tags")["models"]:
        if entry["name"] != model or entry.get("remote_model") or entry.get("remote_host"):
            continue
        if entry["details"].get("format") == "gguf":
            return entry["digest"]
    raise ValueError(f"expected an installed local GGUF model with exact tag {model!r}. Check ollama list")


def classify_context(record, index, model):
    reply = ollama("chat", {
        "model": model, "stream": False, "think": False, "format": FORMAT,
        "options": {"temperature": 0, "num_predict": 256},
        "messages": [{"role": "system", "content": C.SYSTEM},
                     {"role": "user", "content": C.user_msg(record, index)}],
    })
    if reply["model"] != model or not reply["done"] or reply.get("done_reason") != "stop":
        raise ValueError("unexpected model or incomplete Ollama response")
    answer = json.loads(reply["message"]["content"])
    stance, use, quote = answer["stance"], answer["use"], answer["quote"]
    if stance not in C.STANCE or use not in C.USE or not isinstance(quote, str):
        raise ValueError("invalid codebook answer")
    n = C.group_n(record, index)
    text, section = C.passage(record, index)
    return {
        "pair_id": record["pair_id"], "ctx": index, "stance": stance, "use": use,
        "group_n": n, "label": C.label(stance, use, n, " ".join((text, section))),
        "quote": quote, "quote_ok": C.quote_ok(quote, text),
        "pt": reply["prompt_eval_count"], "ct": reply["eval_count"],
    }


def run(path, model, limit):
    digest = local_digest(model)
    edition = {"model": model, "model_id": f"ollama/{model}@{digest}",
               "codebook": C.CODEBOOK, "prompt_sha256": editions.prompt_sha(C),
               "run_date": datetime.now(timezone.utc).date().isoformat()}
    count = 0
    with gzip.open(path, "rt", encoding="utf-8") as source:
        for line in source:
            record = json.loads(line)
            if record["status"] != "ok" or record.get("is_notice"):
                continue
            for i in range(len(record["contexts"])):
                row = classify_context(record, i, model)
                print(json.dumps({**edition, **row}, ensure_ascii=False), flush=True)
                count += 1
                if count == limit:
                    return
    raise ValueError(f"found only {count} of {limit} requested contexts")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="qwen2.5:1.5b")
    parser.add_argument("--input", type=Path, default=Path("data/stage2_v31.jsonl.gz"))
    parser.add_argument("--limit", type=int, default=1)
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")
    try:
        run(args.input, args.model, args.limit)
    except (OSError, http.client.HTTPException, EOFError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"Local audit failed: {error}")
