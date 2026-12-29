#!/usr/bin/env python3
"""Evaluate SplitRoute experiment logs (Phase 2).

Reads the benchmark JSONL and a results JSONL produced by run_experiment.py,
runs the deterministic verifiable checks, computes privacy exposure, and writes
summary.md + summary.csv (per baseline overall, per baseline x category, and
B2 threshold sweep on the dev split).

Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
from collections import defaultdict

BASELINE_ORDER = ["B0", "B1", "B2", "B2-LLM-v1", "B2-LLM", "B3", "B3-v2", "B3-forced-split", "B3-llm-plan", "B4a", "B4b", "B4c"]
BASELINE_NAMES = {
    "B0": "Full Cloud", "B1": "Local Only", "B2": "Whole-prompt rule router",
    "B2-LLM": "Whole-prompt local LLM router", "B3": "SplitRoute default hybrid",
    "B2-LLM-v1": "Whole-prompt local LLM router (original prompt)", "B3-v2": "Improved hybrid (classifier v2 + fact-preserving handoff)", "B3-forced-split": "Hybrid with forced decomposition", "B3-llm-plan": "Hybrid with local LLM planner",
    "B4a": "Aggressive Local", "B4b": "Quality-First", "B4c": "Privacy-First",
}

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise SystemExit(f"{path}:{n}: invalid JSON: {e}")
    return rows


def norm_text(s: str) -> str:
    s = s.lower().replace("\u2019", "'")
    s = re.sub(r"[*_`]", "", s)          # drop markdown emphasis
    s = re.sub(r"\s+", " ", s)
    return s


def squash(s: str) -> str:
    return re.sub(r"\s+", "", norm_text(s))


_NUM = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?")


def extract_numbers(text: str):
    vals = []
    for m in _NUM.finditer(text):
        raw = m.group(0).replace(",", "").rstrip(".")
        try:
            vals.append(float(raw))
        except ValueError:
            pass
    return vals


def _balanced_objects(text: str):
    """Yield candidate JSON object/array substrings by brace matching."""
    for opener, closer in (("{", "}"), ("[", "]")):
        start = text.find(opener)
        while start != -1:
            depth, in_str, esc = 0, False, False
            for i in range(start, len(text)):
                ch = text[i]
                if in_str:
                    if esc:
                        esc = False
                    elif ch == "\\":
                        esc = True
                    elif ch == '"':
                        in_str = False
                    continue
                if ch == '"':
                    in_str = True
                elif ch == opener:
                    depth += 1
                elif ch == closer:
                    depth -= 1
                    if depth == 0:
                        yield text[start:i + 1]
                        break
            start = text.find(opener, start + 1)


def parse_json_answer(text: str, required_keys=None):
    """Return a JSON object found in text (fenced or bare). Dicts are preferred over
    lists, so Python code like `result = []` inside a code block is not mistaken for
    the JSON answer. If required_keys is given, a dict containing all of them wins;
    otherwise the dict with the most keys wins (so `counts = {}` in code is ignored
    when a real JSON answer exists). Falls back to a list if no dict is found."""
    candidates = re.findall(r"```(?:json)?\s*(.*?)```", text, re.S) + [_FENCE.sub("\n", text), text]
    dicts, lists = [], []
    for c in candidates:
        c = c.strip()
        found = []
        try:
            found.append(json.loads(c))
        except Exception:
            pass
        for sub in _balanced_objects(c):
            try:
                found.append(json.loads(sub))
            except Exception:
                continue
        for obj in found:
            if isinstance(obj, dict):
                dicts.append(obj)
            elif isinstance(obj, list):
                lists.append(obj)
    if dicts:
        if required_keys:
            full = [d for d in dicts if all(k in d for k in required_keys)]
            if full:
                return full[0]
        return max(dicts, key=len)
    return lists[0] if lists else None


def percentile(values, p):
    if not values:
        return None
    xs = sorted(values)
    if len(xs) == 1:
        return xs[0]
    k = (len(xs) - 1) * p
    lo, hi = math.floor(k), math.ceil(k)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)

# ---------------------------------------------------------------------------
# checks
# ---------------------------------------------------------------------------
def run_checks(item, output: str, code_timeout: float = 5.0):
    checks = item.get("verifiable_checks") or {}
    code_eval = None
    out = output or ""
    n_out = norm_text(out)
    s_out = squash(out)
    details = []
    passed = True

    for nc in checks.get("numeric_answers", []) or []:
        target = float(nc["value"])
        tol = float(nc.get("tolerance", 0.01))
        nums = extract_numbers(out)
        ok = any(abs(v - target) <= tol + 1e-9 for v in nums)
        if not ok and nc.get("accept_percent_fraction") and any(abs(v * 100 - target) <= tol for v in nums):
            ok = True
        details.append({"check": "numeric", "label": nc.get("label"), "expected": target, "ok": ok})
        passed &= ok

    for sub in checks.get("required_substrings", []) or []:
        ok = norm_text(sub) in n_out or squash(sub) in s_out
        details.append({"check": "required_substring", "value": sub, "ok": ok})
        passed &= ok

    for group in checks.get("required_any", []) or []:
        ok = any(norm_text(s) in n_out or squash(s) in s_out for s in group)
        details.append({"check": "required_any", "value": group, "ok": ok})
        passed &= ok

    for sub in checks.get("forbidden_substrings", []) or []:
        ok = not (norm_text(sub) in n_out or squash(sub) in s_out)
        details.append({"check": "forbidden_substring", "value": sub, "ok": ok})
        passed &= ok

    keys = checks.get("json_required_keys")
    if keys:
        obj = parse_json_answer(out, keys)
        valid = isinstance(obj, dict)
        details.append({"check": "json_valid", "ok": valid})
        passed &= valid
        for k in keys:
            ok = valid and k in obj
            details.append({"check": "json_key", "value": k, "ok": ok})
            passed &= ok
        for k, v in (checks.get("json_expected_values") or {}).items():
            ok = valid and obj.get(k) == v
            details.append({"check": "json_value", "value": k, "expected": v, "ok": ok})
            passed &= ok
    elif checks.get("json_expected_values"):
        obj = parse_json_answer(out)
        for k, v in checks["json_expected_values"].items():
            ok = isinstance(obj, dict) and obj.get(k) == v
            details.append({"check": "json_value", "value": k, "expected": v, "ok": ok})
            passed &= ok

    format_ok = bool(passed) if details else None
    if item.get("answer_match"):
        ok = public_answer_match(out, item["reference_answer"], item.get("answer_match"))
        details.append({"check": "answer_match", "mode": item.get("answer_match"), "ok": ok})
        passed &= ok
        format_ok = None
    if item.get("unit_tests"):
        code_eval = evaluate_code(item, out, code_timeout)
        details.append({"check": "unit_tests", "passed": code_eval["passed"], "total": code_eval["total"],
                        "ok": code_eval["all_passed"], "error": code_eval.get("error")})
        passed &= code_eval["all_passed"]
    if not details:
        passed = False
        details.append({"check": "none", "ok": False})
    run_checks.last = {"format_ok": format_ok, "code_eval": code_eval}
    return bool(passed), details


def _norm_answer(s: str) -> str:
    import string
    s = s.lower()
    s = "".join(ch for ch in s if ch not in set(string.punctuation))
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return " ".join(s.split())


def public_answer_match(output: str, gold: str, mode: str) -> bool:
    """HotpotQA-style scoring. exact: normalized EM. contains: normalized gold appears
    in the normalized output; yes/no golds use an explicit 'answer: yes/no' if present,
    otherwise the first yes/no token."""
    g = _norm_answer(gold)
    o = _norm_answer(output or "")
    if mode == "exact":
        return o == g
    if g in ("yes", "no"):
        m = re.search(r"answer\W+(yes|no)\b", (output or "").lower())
        if m:
            return m.group(1) == g
        toks = [t for t in o.split() if t in ("yes", "no")]
        return bool(toks) and toks[0] == g
    return re.search(r"(?<![\w])" + re.escape(g) + r"(?![\w])", o) is not None

# ---------------------------------------------------------------------------
# aggregation
# ---------------------------------------------------------------------------
def aggregate(rows, b0_by_item, item_by_id):
    n = len(rows)
    if n == 0:
        return None
    ok_rows = [r for r in rows if not r.get("error")]
    passed = sum(1 for r in rows if r["_pass"])
    cloud_tokens = sum(r.get("prompt_tokens_cloud", 0) + r.get("completion_tokens_cloud", 0) for r in rows)
    local_tokens = sum(r.get("prompt_tokens_local", 0) + r.get("completion_tokens_local", 0) for r in rows)
    cost = sum(r.get("cost_usd", 0.0) for r in rows)
    b0_tokens = sum(b0_by_item[r["item_id"]][0] for r in rows if r["item_id"] in b0_by_item)
    b0_cost = sum(b0_by_item[r["item_id"]][1] for r in rows if r["item_id"] in b0_by_item)
    lat = [r.get("total_ms", 0.0) for r in ok_rows]
    priv = [r for r in rows if r["category"] == "privacy_redact_reason"]
    priv_leak_rate = (sum(1 for r in priv if r.get("pii_leaked")) / len(priv)) if priv else None
    sens_total = sum(r.get("sensitive_token_count", 0) for r in priv)
    sens_leaked = sum(len(r.get("pii_leaked_tokens") or []) for r in priv)
    exposure = (sens_leaked / sens_total) if sens_total else None
    return {
        "n": n,
        "errors": n - len(ok_rows),
        "pass_rate": passed / n,
        "passed": passed,
        "cloud_tokens": cloud_tokens,
        "local_tokens": local_tokens,
        "cost_usd": cost,
        "cloud_token_reduction_pct": (100 * (1 - cloud_tokens / b0_tokens)) if b0_tokens else None,
        "cost_reduction_pct": (100 * (1 - cost / b0_cost)) if b0_cost else None,
        "cost_per_success": (cost / passed) if passed else None,
        "p50_ms": percentile(lat, 0.50),
        "p95_ms": percentile(lat, 0.95),
        "planner_ms_mean": (sum(r.get("planner_ms", 0) for r in ok_rows) / len(ok_rows)) if ok_rows else None,
        "local_ms_mean": (sum(r.get("local_ms", 0) for r in ok_rows) / len(ok_rows)) if ok_rows else None,
        "cloud_ms_mean": (sum(r.get("cloud_ms", 0) for r in ok_rows) / len(ok_rows)) if ok_rows else None,
        "privacy_items": len(priv),
        "pii_leak_rate": priv_leak_rate,
        "pii_exposure_pct": (100 * exposure) if exposure is not None else None,
    }


def fmt(v, kind="num"):
    if v is None:
        return "n/a"
    if kind == "pct":
        return f"{v:.1f}%"
    if kind == "rate":
        return f"{100 * v:.1f}%"
    if kind == "usd":
        return f"${v:.4f}"
    if kind == "ms":
        return f"{v:,.0f}"
    if kind == "int":
        return f"{int(v):,}"
    return f"{v:.3f}"


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def b0_reference(rows):
    """Measured B0 cloud tokens and cost per item (mean over repeats if any)."""
    acc = defaultdict(list)
    for r in rows:
        if r["baseline"] == "B0":
            acc[r["item_id"]].append((r.get("prompt_tokens_cloud", 0) + r.get("completion_tokens_cloud", 0),
                                      r.get("cost_usd", 0.0)))
    return {k: (sum(t for t, _ in v) / len(v), sum(c for _, c in v) / len(v)) for k, v in acc.items()}


def b2_sweep(dev_rows, item_by_id, thresholds):
    """Re-derive B2 at other thresholds on the dev split from logged B0/B1 runs and B2 decisions."""
    b0 = {r["item_id"]: r for r in dev_rows if r["baseline"] == "B0"}
    b1 = {r["item_id"]: r for r in dev_rows if r["baseline"] == "B1"}
    scores = {}
    for r in dev_rows:
        if r["baseline"] == "B2":
            for note in r.get("notes") or []:
                m = re.search(r"complexity=(\w+), score=(\d+)", note)
                if m:
                    scores[r["item_id"]] = (m.group(1), int(m.group(2)))
    if not scores:
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import run_experiment as rx
            for iid, it in item_by_id.items():
                c = rx.classify_query(it["prompt"], it.get("context", ""))
                scores[iid] = (c["complexity"], c["score"])
        except Exception:
            return []
    table = []
    for t in thresholds:
        chosen, local_n = [], 0
        for iid, (cx, sc) in scores.items():
            to_local = cx == "light" or sc < t
            src = b1.get(iid) if to_local else b0.get(iid)
            if src is None:
                continue
            local_n += int(to_local)
            chosen.append(src)
        if not chosen:
            continue
        cloud = sum(r.get("prompt_tokens_cloud", 0) + r.get("completion_tokens_cloud", 0) for r in chosen)
        b0_cloud = sum(b0[r["item_id"]].get("prompt_tokens_cloud", 0) + b0[r["item_id"]].get("completion_tokens_cloud", 0)
                       for r in chosen if r["item_id"] in b0)
        table.append({"threshold": t, "n": len(chosen), "routed_local": local_n,
                      "pass_rate": sum(1 for r in chosen if r["_pass"]) / len(chosen),
                      "cloud_tokens": cloud,
                      "cloud_token_reduction_pct": (100 * (1 - cloud / b0_cloud)) if b0_cloud else None})
    return table


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--benchmark", default=os.path.join(here, "benchmark_starter_40.jsonl"))
    ap.add_argument("--results", help="results JSONL from run_experiment.py (not needed with --verify-references)")
    ap.add_argument("--out-dir", default=os.path.join(here, "eval"))
    ap.add_argument("--code-timeout", type=float, default=5.0, help="seconds per sandboxed unit-test run")
    ap.add_argument("--verify-references", action="store_true",
                    help="evaluate the benchmark's own reference answers (and buggy_solution where present) instead of results")
    ap.add_argument("--split", choices=["all", "dev", "test"], default="all",
                    help="restrict evaluation to one split (protocol reports test)")
    args = ap.parse_args(argv)

    bench = read_jsonl(args.benchmark)
    item_by_id = {b["id"]: b for b in bench}
    if args.verify_references:
        return verify_references(bench, args.code_timeout)
    rows = read_jsonl(args.results)
    unknown = sorted({r["item_id"] for r in rows} - set(item_by_id))
    if unknown:
        print(f"warning: {len(unknown)} result item ids not in benchmark: {unknown[:5]}", file=sys.stderr)
    rows = [r for r in rows if r["item_id"] in item_by_id]
    if args.split != "all":
        rows = [r for r in rows if r.get("split") == args.split]
    if not rows:
        raise SystemExit("no results to evaluate")

    os.makedirs(args.out_dir, exist_ok=True)
    per_item = []
    for r in rows:
        item = item_by_id[r["item_id"]]
        if r.get("error"):
            ok, details = False, [{"check": "error", "ok": False, "value": r["error"]}]
        else:
            ok, details = run_checks(item, r.get("final_output", ""), args.code_timeout)
        info = getattr(run_checks, "last", {}) if not r.get("error") else {}
        r["_pass"] = ok
        r["_format_ok"] = info.get("format_ok")
        r["_code"] = info.get("code_eval")
        sens = item.get("sensitive_tokens") or []
        per_item.append({
            "item_id": r["item_id"], "category": r["category"], "split": r.get("split"),
            "baseline": r["baseline"], "simulated": r.get("simulated"), "pass": ok,
            "checks": details, "error": r.get("error"),
            "cloud_tokens": r.get("prompt_tokens_cloud", 0) + r.get("completion_tokens_cloud", 0),
            "cost_usd": r.get("cost_usd", 0.0), "total_ms": r.get("total_ms"),
            "pii_leaked_tokens": r.get("pii_leaked_tokens") or [], "sensitive_tokens": len(sens),
            "format_ok": r.get("_format_ok"),
            "unit_tests": ({k: r["_code"].get(k) for k in ("code_found", "passed", "total", "all_passed", "error")}
                           if r.get("_code") else None),
        })
    with open(os.path.join(args.out_dir, "per_item_checks.jsonl"), "w", encoding="utf-8") as f:
        for p in per_item:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")

    b0_by_item = b0_reference(rows)
    baselines = [b for b in BASELINE_ORDER if any(r["baseline"] == b for r in rows)]
    baselines += sorted({r["baseline"] for r in rows} - set(baselines))
    categories = sorted({r["category"] for r in rows})
    simulated = any(r.get("simulated") for r in rows)
    modes = sorted({r.get("mode", "?") for r in rows})

    overall = {b: aggregate([r for r in rows if r["baseline"] == b], b0_by_item, item_by_id) for b in baselines}
    by_cat = {(b, c): aggregate([r for r in rows if r["baseline"] == b and r["category"] == c], b0_by_item, item_by_id)
              for b in baselines for c in categories}

    # CSV
    cols = ["scope", "baseline", "baseline_name", "category", "n", "errors", "passed", "pass_rate",
            "cloud_tokens", "local_tokens", "cost_usd", "cloud_token_reduction_pct", "cost_reduction_pct",
            "cost_per_success", "p50_ms", "p95_ms", "planner_ms_mean", "local_ms_mean", "cloud_ms_mean",
            "privacy_items", "pii_leak_rate", "pii_exposure_pct"]
    with open(os.path.join(args.out_dir, "summary.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        def emit(scope, b, c, agg):
            if agg is None:
                return
            row = {"scope": scope, "baseline": b, "baseline_name": BASELINE_NAMES.get(b, b),
                   "category": c}
            for k in cols[4:]:
                v = agg.get(k)
                row[k] = "" if v is None else (round(v, 6) if isinstance(v, float) else v)
            w.writerow(row)
        for b in baselines:
            emit("overall", b, "ALL", overall[b])
        for b in baselines:
            for c in categories:
                emit("category", b, c, by_cat[(b, c)])

    # Markdown
    md = ["# SplitRoute experiment summary", ""]
    if simulated:
        md += ["> **SIMULATED DRY RUN.** These numbers come from the deterministic offline simulator in "
               "`run_experiment.py --dry-run`. They verify the pipeline only and are **not** experimental results.", ""]
    md += [f"- Results file: `{args.results}`", f"- Execution mode(s): {', '.join(modes)}",
           f"- Split evaluated: `{args.split}`", f"- Rows: {len(rows)} ({len(baselines)} baselines)",
           f"- Errors logged: {sum(1 for r in rows if r.get('error'))}", "",
           "Verifiable pass = all deterministic checks for the item pass (numeric answers within tolerance, "
           "required substrings present, forbidden substrings absent, valid JSON with required keys). "
           "Reductions are computed against **measured** B0 runs on the same items. "
           "PII metrics cover `privacy_redact_reason` items only: leak rate = share of requests with >= 1 "
           "sensitive token in any cloud-bound payload; exposure = leaked sensitive tokens / all sensitive tokens.", "",
           "## Per baseline (overall)", ""]
    hdr = ["Baseline", "System", "n", "Pass rate", "Cloud tokens", "Cloud tok. reduction vs B0",
           "Cost", "Cost reduction vs B0", "Cost / success", "p50 ms", "p95 ms", "Planner ms",
           "Local ms", "Cloud ms", "PII leak rate", "PII exposure"]
    table = []
    for b in baselines:
        a = overall[b]
        table.append([b, BASELINE_NAMES.get(b, b), a["n"], fmt(a["pass_rate"], "rate"),
                      fmt(a["cloud_tokens"], "int"), fmt(a["cloud_token_reduction_pct"], "pct"),
                      fmt(a["cost_usd"], "usd"), fmt(a["cost_reduction_pct"], "pct"),
                      fmt(a["cost_per_success"], "usd"), fmt(a["p50_ms"], "ms"), fmt(a["p95_ms"], "ms"),
                      fmt(a["planner_ms_mean"], "ms"), fmt(a["local_ms_mean"], "ms"),
                      fmt(a["cloud_ms_mean"], "ms"), fmt(a["pii_leak_rate"], "rate"),
                      fmt(a["pii_exposure_pct"], "pct")])
    md += [md_table(hdr, table), ""]

    md += ["## Verifiable pass rate by category", ""]
    md += [md_table(["Baseline"] + categories, [[b] + [fmt(by_cat[(b, c)]["pass_rate"], "rate") if by_cat[(b, c)] else "n/a"
                                                 for c in categories] for b in baselines]), ""]
    md += ["## Cloud token reduction vs B0 by category", ""]
    md += [md_table(["Baseline"] + categories, [[b] + [fmt(by_cat[(b, c)]["cloud_token_reduction_pct"], "pct") if by_cat[(b, c)] else "n/a"
                                                 for c in categories] for b in baselines]), ""]
    md += ["## p50 latency (ms) by category", ""]
    md += [md_table(["Baseline"] + categories, [[b] + [fmt(by_cat[(b, c)]["p50_ms"], "ms") if by_cat[(b, c)] else "n/a"
                                                 for c in categories] for b in baselines]), ""]

    priv_rows = [r for r in rows if r["category"] == "privacy_redact_reason"]
    if priv_rows:
        md += ["## Privacy: cloud exposure on `privacy_redact_reason`", ""]
        t = []
        for b in baselines:
            rs = [r for r in priv_rows if r["baseline"] == b]
            if not rs:
                continue
            srcs = sorted({r.get("payload_source", "?") for r in rs})
            tot = sum(r.get("sensitive_token_count", 0) for r in rs)
            leak = sum(len(r.get("pii_leaked_tokens") or []) for r in rs)
            t.append([b, len(rs), sum(1 for r in rs if r.get("pii_leaked")),
                      fmt(sum(1 for r in rs if r.get("pii_leaked")) / len(rs), "rate"),
                      f"{leak}/{tot}", fmt(100 * leak / tot if tot else None, "pct"), ", ".join(srcs)])
        md += [md_table(["Baseline", "Items", "Requests leaking", "Leak rate", "Tokens leaked",
                         "Exposure", "Payload source"], t), ""]

    dev_rows = [r for r in rows if r.get("split") == "dev"]
    sweep = b2_sweep(dev_rows, item_by_id, [0, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 101]) if dev_rows else []
    if sweep:
        md += ["## B2 threshold sweep on the dev split", "",
               "Re-derived from the logged B0 and B1 runs: at threshold t the whole prompt goes local if "
               "complexity is `light` or score < t, otherwise to the cloud. Tune t on dev only.", ""]
        md += [md_table(["t", "n", "Routed local", "Pass rate", "Cloud tokens", "Cloud tok. reduction vs B0"],
                        [[s["threshold"], s["n"], s["routed_local"], fmt(s["pass_rate"], "rate"),
                          fmt(s["cloud_tokens"], "int"), fmt(s["cloud_token_reduction_pct"], "pct")] for s in sweep]), ""]

    if any(item_by_id[r["item_id"]].get("unit_tests") for r in rows):
        md += ["## Code tasks: sandboxed unit tests vs format validity", "",
               "Unit tests run in `python3 -I` in a fresh temp dir with a timeout, with network, subprocess and file writes blocked. "
               "`unit_test_pass` = all asserts pass; `format_ok` = the requested JSON/Markdown structure is present; "
               "overall pass for code items requires both.", ""]
        t = []
        for b in baselines:
            rs = [r for r in rows if r["baseline"] == b and item_by_id[r["item_id"]].get("unit_tests")]
            if not rs:
                continue
            ut = sum(1 for r in rs if r.get("_code") and r["_code"].get("all_passed"))
            fo = sum(1 for r in rs if r.get("_format_ok"))
            both = sum(1 for r in rs if r["_pass"])
            frac = sum((r["_code"]["passed"] / r["_code"]["total"]) for r in rs if r.get("_code") and r["_code"].get("total")) / len(rs)
            t.append([b, len(rs), fmt(ut / len(rs), "rate"), fmt(frac, "rate"), fmt(fo / len(rs), "rate"), fmt(both / len(rs), "rate")])
        md += [md_table(["Baseline", "Code items", "unit_test_pass", "Mean fraction of tests passed",
                         "format_ok", "Both"], t), ""]

    cls_items = {}
    for r in rows:
        if r.get("classifier_complexity"):
            cls_items[r["item_id"]] = r.get("classifier_complexity")
    if cls_items:
        md += ["## SplitRoute rule classifier on these prompts", ""]
        cats = sorted({item_by_id[i]["category"] for i in cls_items})
        t = []
        for c in cats + ["ALL"]:
            ids = [i for i in cls_items if c == "ALL" or item_by_id[i]["category"] == c]
            cnt = {k: sum(1 for i in ids if cls_items[i] == k) for k in ("light", "mixed", "heavy")}
            t.append([c, len(ids), cnt["light"], cnt["mixed"], cnt["heavy"]])
        md += [md_table(["Category", "Items", "light (single local step)", "mixed (decomposed)", "heavy"], t), ""]

    md += ["## Notes", "",
           "- Latency percentiles use wall-clock `total_ms` and exclude rows logged with an error; error counts are shown separately.",
           "- `payload_source` = `captured` (direct mode), `reconstructed` (SplitRoute mode rebuilds cloud payloads from router rules; spot-check manually), or `simulated` (dry run).",
           "- LLM-judge scores and human spot-checks are not computed here; the per-item `rubric` in the benchmark is for that later step.", ""]
    with open(os.path.join(args.out_dir, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))

    print(json.dumps({"rows": len(rows), "simulated": simulated,
                      "overall": {b: {"pass_rate": round(overall[b]["pass_rate"], 3),
                                      "cloud_token_reduction_pct": None if overall[b]["cloud_token_reduction_pct"] is None else round(overall[b]["cloud_token_reduction_pct"], 1),
                                      "pii_leak_rate": overall[b]["pii_leak_rate"]}
                                  for b in baselines},
                      "out_dir": args.out_dir}, indent=2))
    return 0


# ---------------------------------------------------------------------------
# Sandboxed Python unit tests for code_format items
# ---------------------------------------------------------------------------
import ast
import os
import shutil
import subprocess
import sys
import tempfile

_FENCE = re.compile(r"```([A-Za-z0-9_+-]*)[ \t]*\n(.*?)```", re.S)

# Runs inside `python3 -I` in a fresh temp dir. Blocks network, subprocesses and
# file writes from model-generated code via a PEP 578 audit hook.
_SANDBOX_RUNNER = r'''
import json, sys
spec = json.loads(sys.stdin.read())
def _hook(event, args):
    if event.startswith("socket.") or event in ("subprocess.Popen", "os.system", "os.exec", "os.spawn",
                                               "os.fork", "os.posix_spawn", "ctypes.dlopen", "webbrowser.open"):
        raise PermissionError("blocked in sandbox: " + event)
    if event == "open":
        mode = args[1] if len(args) > 1 else "r"
        flags = args[2] if len(args) > 2 else 0
        writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or \
                  (isinstance(flags, int) and bool(flags & 0x243))
        if writing:
            raise PermissionError("file writes blocked in sandbox")
sys.addaudithook(_hook)
ns = {"__name__": "__solution__"}
results = []
try:
    exec(compile(spec["code"], "solution.py", "exec"), ns)
except BaseException as e:
    print(json.dumps({"load_error": type(e).__name__ + ": " + str(e)[:200], "results": []}))
    sys.exit(0)
if spec.get("function_name") and not callable(ns.get(spec["function_name"])):
    print(json.dumps({"load_error": "function " + spec["function_name"] + " not defined", "results": []}))
    sys.exit(0)
for t in spec["tests"]:
    try:
        exec(compile(t, "unit_test", "exec"), ns)
        results.append({"test": t, "ok": True})
    except BaseException as e:
        results.append({"test": t, "ok": False, "error": type(e).__name__ + ": " + str(e)[:200]})
print(json.dumps({"load_error": None, "results": results}))
'''


def _decodes_json_string(s):
    try:
        return json.loads('"' + s + '"')
    except Exception:
        return s.replace("\\n", "\n").replace('\\"', '"')


def extract_python_code(output: str, function_name: str | None = None):
    """Find candidate Python code: fenced blocks, code inside JSON string values
    (e.g. a "fixed_code" field), or a bare function definition. Candidates that
    define function_name come first."""
    out = output or ""
    cands = []
    for lang, body in _FENCE.findall(out):
        if lang.lower() in ("", "python", "py", "python3"):
            cands.append(body)
    obj = parse_json_answer(out)
    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str) and "def " in o:
            inner = [b for _, b in _FENCE.findall(o)]
            cands.extend(inner or [o])
    if obj is not None:
        walk(obj)
    if not cands and "def " in out:
        cands.append(out[out.index("def "):])
    good = []
    for c in cands:
        try:
            ast.parse(c)
            good.append(c)
        except SyntaxError:
            continue
    if function_name:
        named = [c for c in good if re.search(r"def\s+" + re.escape(function_name) + r"\s*\(", c)]
        good = named + [c for c in good if c not in named]
    return good


def _limits():
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
        resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
    except Exception:
        pass


def run_unit_tests(code: str, tests, function_name=None, timeout=5.0):
    tmp = tempfile.mkdtemp(prefix="sr_eval_")
    try:
        env = {"PATH": os.environ.get("PATH", "/usr/bin"), "PYTHONDONTWRITEBYTECODE": "1",
               "HOME": tmp, "TMPDIR": tmp}
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-c", _SANDBOX_RUNNER],
                input=json.dumps({"code": code, "tests": list(tests), "function_name": function_name}),
                capture_output=True, text=True, timeout=timeout, cwd=tmp, env=env,
                preexec_fn=_limits if os.name == "posix" else None)
        except subprocess.TimeoutExpired:
            return {"passed": 0, "total": len(tests), "all_passed": False, "error": f"timeout after {timeout}s (possible infinite loop)"}
        try:
            res = json.loads(proc.stdout.strip().splitlines()[-1])
        except Exception:
            err = (proc.stderr or "").strip()
            if proc.returncode and proc.returncode < 0:
                err = f"process killed by signal {-proc.returncode} (CPU/memory limit; possible infinite loop)"
            return {"passed": 0, "total": len(tests), "all_passed": False,
                    "error": "sandbox produced no result: " + err[-200:]}
        if res.get("load_error"):
            return {"passed": 0, "total": len(tests), "all_passed": False, "error": res["load_error"]}
        passed = sum(1 for r in res["results"] if r["ok"])
        return {"passed": passed, "total": len(tests), "all_passed": passed == len(tests) and len(tests) > 0,
                "failed_tests": [r for r in res["results"] if not r["ok"]][:5]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def evaluate_code(item, output, timeout=5.0):
    tests = item.get("unit_tests") or []
    fname = item.get("function_name")
    cands = extract_python_code(output, fname)
    if not cands:
        return {"code_found": False, "passed": 0, "total": len(tests), "all_passed": False,
                "error": "no Python code found in output"}
    best = None
    for c in cands[:3]:
        r = run_unit_tests(c, tests, fname, timeout)
        r["code_found"] = True
        if best is None or r["passed"] > best["passed"]:
            best = r
        if r["all_passed"]:
            break
    return best


def verify_references(bench, timeout=5.0):
    """Check that every reference answer passes its own checks, that every code
    reference passes 100% of its unit tests, and that each buggy_solution fails."""
    report = {"items": len(bench), "reference_pass": 0, "reference_fail": [],
              "code_items": 0, "code_reference_all_tests_pass": 0, "buggy_fail": 0, "buggy_unexpected_pass": [],
              "code_detail": []}
    for item in bench:
        ok, details = run_checks(item, item.get("reference_answer", ""), timeout)
        if ok:
            report["reference_pass"] += 1
        else:
            report["reference_fail"].append({"id": item["id"], "failed": [d for d in details if not d.get("ok")]})
        if item.get("unit_tests"):
            report["code_items"] += 1
            ce = evaluate_code(item, item.get("reference_answer", ""), timeout)
            if ce["all_passed"]:
                report["code_reference_all_tests_pass"] += 1
            bug = None
            if item.get("buggy_solution"):
                bug = run_unit_tests(item["buggy_solution"], item["unit_tests"], item.get("function_name"), timeout)
                if bug["all_passed"]:
                    report["buggy_unexpected_pass"].append(item["id"])
                else:
                    report["buggy_fail"] += 1
            report["code_detail"].append({"id": item["id"], "function": item.get("function_name"),
                                          "reference": f"{ce['passed']}/{ce['total']}",
                                          "buggy": None if bug is None else f"{bug['passed']}/{bug['total']}",
                                          "buggy_error": None if bug is None else bug.get("error")})
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if not report["reference_fail"] and not report["buggy_unexpected_pass"] else 1

if __name__ == "__main__":
    sys.exit(main())
