#!/usr/bin/env python3
"""Phase 4 controlled ablations for SplitRoute:
  B3-v4       SplitRoute + Local CPU NER (spaCy en_core_web_md) + Regex Gate (intent-gated)
  B_fp_v4     Matched Full-Prompt Redaction -> Cloud (no local LLM extraction; same light vs cloud route)
  B3-v4-auto  Always-On Automatic Outbound Scrub Gate (runs regex + NER on EVERY cloud-bound payload)

Imports SplitRoute's exact planner, classifier v2, regex scrubber, and DirectEngine
from __ART__/run_experiment.py without modifying it.
"""
from __future__ import annotations

import os as _os
__ART__ = _os.environ.get("SPLITROUTE_ARTIFACT") or _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import argparse
import datetime as _dt
import json
import os
import re
import sys
import time

sys.path.insert(0, __ART__ + "")
import spacy  # noqa: E402
import run_experiment as rexp  # noqa: E402

PHASE4_BASELINES = ["B3-v4", "B_fp_v4", "B3-v4-auto"]

# Generic structural sanity guard for spaCy PERSON spans (selected on Dev-20 only):
# 1-4 alphabetic/apostrophe/hyphen/dot title-cased words, no digits, no ALL-CAPS acronyms.
_VALID_PERSON_RE = re.compile(
    r"^[A-Z][a-zA-Z'\u2019\.-]+(?:\s+[A-Z][a-zA-Z'\u2019\.-]+){0,3}$"
)


def is_plausible_person(span_text: str) -> bool:
    s = span_text.strip()
    if len(s) < 3 or len(s) > 50:
        return False
    if any(ch.isdigit() for ch in s):
        return False
    if s.isupper():
        return False
    return bool(_VALID_PERSON_RE.match(s))


_NLP_CACHE = {}


def get_nlp(model_name: str = "en_core_web_md"):
    if model_name not in _NLP_CACHE:
        _NLP_CACHE[model_name] = spacy.load(
            model_name, disable=["tagger", "parser", "attribute_ruler", "lemmatizer"]
        )
    return _NLP_CACHE[model_name]


class HybridPIIScrubber(rexp.GenericPIIScrubber):
    """GenericPIIScrubber (regex) + local CPU spaCy NER PERSON pass.
    Tracks exact CPU NER latency, regex vs NER replacement counts, and masked values."""

    def __init__(self, ner_model: str = "en_core_web_md"):
        super().__init__()
        self.nlp = get_nlp(ner_model)
        self.ner_ms = 0.0
        self.regex_replacements = 0
        self.ner_replacements = 0
        self.masked_items = []  # list of {"placeholder": ph, "value": val, "source": "regex"|"ner"}
        self._recorded_values = set()

    def _record_new(self, source: str):
        added = 0
        for val, ph in self.map.items():
            if val not in self._recorded_values:
                self._recorded_values.add(val)
                self.masked_items.append({"placeholder": ph, "value": val, "source": source})
                added += 1
        return added

    def scrub(self, text: str) -> str:
        if not text:
            return text
        # Stage 1: exact B3-v3 generic regex scrubber
        after_regex = super().scrub(text)
        self.regex_replacements += self._record_new("regex")

        # Stage 2: protect existing placeholders, then run local CPU NER for PERSON spans
        saved = []

        def _save(m):
            saved.append(m.group(0))
            return f"\x00{len(saved) - 1}\x00"

        self._reserve_existing(after_regex)
        protected = rexp._B3V3_PLACEHOLDER_RE.sub(_save, after_regex)

        t0 = time.perf_counter()
        doc = self.nlp(protected)
        self.ner_ms += (time.perf_counter() - t0) * 1000.0

        ner_persons = []
        for ent in doc.ents:
            if ent.label_ == "PERSON":
                val = ent.text.strip()
                if is_plausible_person(val) and "\x00" not in val:
                    ner_persons.append(val)

        out = protected
        for full in sorted(set(ner_persons), key=len, reverse=True):
            ph = self._ph("PERSON", full)
            for part in full.split():
                clean_part = part.strip(".,'\"")
                if len(clean_part) >= 3 and clean_part[0].isupper() and not clean_part.isupper():
                    self.person_parts.setdefault(clean_part, ph)
            out = re.sub(
                r"(?<![\w'\u2019-])" + re.escape(full) + r"(?![\w'\u2019-])",
                ph,
                out,
            )

        # Standalone mentions of newly detected person name components (first name, etc.)
        for part, ph in sorted(self.person_parts.items(), key=lambda kv: -len(kv[0])):
            out = re.sub(
                r"(?<![\w'\u2019-])" + re.escape(part) + r"(?![\w'\u2019-])",
                ph,
                out,
            )

        self.ner_replacements += self._record_new("ner")
        return re.sub(r"\x00(\d+)\x00", lambda m: saved[int(m.group(1))], out)


class Phase4DirectEngine(rexp.DirectEngine):
    """Extends DirectEngine with B3-v4, B_fp_v4, and B3-v4-auto."""

    def __init__(self, args, budget: rexp.Budget):
        super().__init__(args, budget)
        self.ner_model = args.ner_model
        # Pre-warm spaCy model outside timed item loops
        get_nlp(self.ner_model)

    def run_phase4(self, item: dict, baseline: str) -> dict:
        rec = rexp.empty_record()
        rec["ner_ms"] = 0.0
        rec["regex_replacements"] = 0
        rec["ner_replacements"] = 0
        rec["gate_active"] = False
        rec["payload_altered"] = False
        rec["masked_items"] = []
        rec["rehydrated"] = False

        t0 = time.perf_counter()
        prompt = item["prompt"]
        context = item.get("context", "")

        t1 = time.perf_counter()
        plan = rexp.plan_b3_v2(prompt, context)
        rec["planner_ms"] = (time.perf_counter() - t1) * 1000.0
        cls = plan["classification"]

        if baseline == "B3-v4":
            gate = rexp.b3v3_gate_active(item)
            rec["gate_active"] = gate
            rec["notes"].append(
                f"B3-v4 classifier v2: complexity={cls['complexity']}, score={cls['score']}, "
                f"steps=" + "->".join(f"{s['kind']}:{s['target']}" for s in plan["steps"]) +
                ("; hybrid regex+NER gate ON" if gate else "; gate off (no redaction requested)")
            )
            self._exec_hybrid(item, plan, rec, gate=gate, allow_rehydrate=not rexp.privacy_requested(prompt, context))

        elif baseline == "B3-v4-auto":
            gate = True
            rec["gate_active"] = True
            rec["notes"].append(
                f"B3-v4-auto classifier v2: complexity={cls['complexity']}, score={cls['score']}, "
                f"steps=" + "->".join(f"{s['kind']}:{s['target']}" for s in plan["steps"]) +
                "; ALWAYS-ON hybrid regex+NER gate"
            )
            self._exec_hybrid(item, plan, rec, gate=True, allow_rehydrate=not rexp.privacy_requested(prompt, context))

        elif baseline == "B_fp_v4":
            has_cloud = any(s["target"] == "cloud" for s in plan["steps"])
            gate = rexp.b3v3_gate_active(item)
            rec["gate_active"] = gate and has_cloud
            if not has_cloud:
                rec["notes"].append(
                    f"B_fp_v4 matched route: light/local only (complexity={cls['complexity']}, score={cls['score']})"
                )
                self._exec_hybrid(item, plan, rec, gate=False, allow_rehydrate=False)
            else:
                rec["notes"].append(
                    f"B_fp_v4 matched route: cloud full-prompt (no local extraction; complexity={cls['complexity']}, "
                    f"score={cls['score']}; gate={'ON' if gate else 'off'})"
                )
                fp_step = rexp._mk(
                    0,
                    "Full query on the cloud frontier model",
                    "full",
                    "cloud",
                    "Answer the user request in full, using all provided context.",
                    cls,
                    prompt,
                )
                fp_step["id"] = "step-1"
                fp_plan = {"mode": "cloud", "classification": cls, "steps": [fp_step]}
                self._exec_hybrid(
                    item, fp_plan, rec, gate=gate, allow_rehydrate=not rexp.privacy_requested(prompt, context)
                )
        else:
            raise ValueError(f"Unknown Phase 4 baseline: {baseline}")

        rec["total_ms"] = (time.perf_counter() - t0) * 1000.0
        rec["cloud_payload_text"] = "\n---\n".join(rec["cloud_payloads"])
        return rec

    def _exec_hybrid(self, item: dict, plan: dict, rec: dict, gate: bool, allow_rehydrate: bool):
        prompt = item["prompt"]
        context = item.get("context", "")
        mode = plan["mode"]
        steps = [dict(s) for s in plan["steps"]]
        scrubber = HybridPIIScrubber(self.ner_model) if gate else None
        prior = []

        for s in steps:
            user = rexp.user_for(s, prompt, context, prior, mode, False, full_prior=True)
            system = s.get("system") or rexp.system_for(s)
            if scrubber is not None and s["target"] == "cloud":
                orig_sys, orig_user = system, user
                system = scrubber.scrub(system)
                user = scrubber.scrub(user)
                if system != orig_sys or user != orig_user:
                    rec["payload_altered"] = True
                rec["notes"].append(
                    f"scrub gate on {s['id']}: regex={scrubber.regex_replacements}, "
                    f"ner={scrubber.ner_replacements}, ner_ms={scrubber.ner_ms:.1f}"
                )
            out = self.call(s["target"], system, user, self.args.max_tokens, rec)
            rec["step_traces"].append({
                "id": s["id"],
                "kind": s["kind"],
                "taskType": s["taskType"],
                "target": s["target"],
                "model": out["model"],
                "input_tokens": out["in"],
                "output_tokens": out["out"],
                "usage_estimated": out["estimated"],
                "latency_ms": round(out["ms"], 1),
                "cost_usd": round(out["cost"], 6),
                "output": out["text"],
            })
            prior.append((s["title"], s["target"], out["text"]))

        final = prior[-1][2] if prior else ""
        if scrubber is not None:
            rec["ner_ms"] = round(scrubber.ner_ms, 2)
            rec["regex_replacements"] = scrubber.regex_replacements
            rec["ner_replacements"] = scrubber.ner_replacements
            rec["masked_items"] = scrubber.masked_items
            if scrubber.map and prior and prior[-1][1] == "cloud" and allow_rehydrate:
                final = scrubber.rehydrate(final)
                rec["rehydrated"] = True
                rec["notes"].append("deterministic rehydration of placeholders in final cloud answer")
        rec["final_output"] = final


class Phase4DryRunEngine:
    """Offline dry-run engine that runs the real planner + real HybridPIIScrubber
    (measuring real CPU NER latency & real scrubbing) without making any LLM API calls."""

    name = "dry-run"

    def __init__(self, args):
        self.args = args
        self.ner_model = args.ner_model
        get_nlp(self.ner_model)

    def run_phase4(self, item: dict, baseline: str) -> dict:
        rec = rexp.empty_record()
        rec["ner_ms"] = 0.0
        rec["regex_replacements"] = 0
        rec["ner_replacements"] = 0
        rec["gate_active"] = False
        rec["payload_altered"] = False
        rec["masked_items"] = []
        rec["rehydrated"] = False

        t0 = time.perf_counter()
        prompt = item["prompt"]
        context = item.get("context", "")
        plan = rexp.plan_b3_v2(prompt, context)
        cls = plan["classification"]
        has_cloud = any(s["target"] == "cloud" for s in plan["steps"])

        if baseline == "B3-v4":
            gate = rexp.b3v3_gate_active(item)
        elif baseline == "B3-v4-auto":
            gate = True
        elif baseline == "B_fp_v4":
            gate = rexp.b3v3_gate_active(item) and has_cloud
        else:
            raise ValueError(baseline)

        rec["gate_active"] = gate
        if has_cloud:
            # Simulate cloud payload as full prompt+context (for B_fp_v4) or extracted text (for B3-v4*)
            payload = f"{prompt}\n\n{context}" if context else prompt
            if gate:
                sc = HybridPIIScrubber(self.ner_model)
                scrubbed = sc.scrub(payload)
                rec["ner_ms"] = round(sc.ner_ms, 2)
                rec["regex_replacements"] = sc.regex_replacements
                rec["ner_replacements"] = sc.ner_replacements
                rec["masked_items"] = sc.masked_items
                rec["payload_altered"] = scrubbed != payload
                rec["cloud_payloads"].append(scrubbed)
                if sc.map and not rexp.privacy_requested(prompt, context):
                    _ = sc.rehydrate(scrubbed)
                    rec["rehydrated"] = True
            else:
                rec["cloud_payloads"].append(payload)

        rec["final_output"] = item.get("reference_answer", "")
        rec["total_ms"] = (time.perf_counter() - t0) * 1000.0
        rec["cloud_payload_text"] = "\n---\n".join(rec["cloud_payloads"])
        return rec


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--direct", action="store_true")
    ap.add_argument("--benchmark", default=__ART__ + "/benchmark/benchmark_120.jsonl")
    ap.add_argument("--split", choices=["all", "dev", "test"], default="test")
    ap.add_argument("--baselines", default="B3-v4,B_fp_v4,B3-v4-auto")
    ap.add_argument("--output", required=True)
    ap.add_argument("--resume", action="store_true", help="skip already-completed (baseline, item_id) rows")
    ap.add_argument("--ollama-url", default="http://127.0.0.1:11435")
    ap.add_argument("--openrouter-url", default="https://openrouter.ai/api/v1")
    ap.add_argument("--local-model", default="qwen2.5:7b-instruct")
    ap.add_argument("--openrouter-model", default="openai/gpt-4o")
    ap.add_argument("--ner-model", default="en_core_web_md")
    ap.add_argument("--max-tokens", type=int, default=1200)
    ap.add_argument("--max-budget-usd", type=float, default=4.0)
    ap.add_argument("--cloud-input-price", type=float, default=2.5)
    ap.add_argument("--cloud-output-price", type=float, default=10.0)
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    items = rexp.load_benchmark(args.benchmark)
    if args.split != "all":
        items = [it for it in items if it.get("split") == args.split]
    baselines = [b.strip() for b in args.baselines.split(",") if b.strip()]
    for b in baselines:
        if b not in PHASE4_BASELINES:
            raise SystemExit(f"Unknown baseline: {b}. Allowed: {PHASE4_BASELINES}")

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    done = set()
    if args.resume and os.path.exists(args.output):
        with open(args.output, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                r = json.loads(line)
                if not r.get("error"):
                    done.add((r["baseline"], r["item_id"]))
        print(f"Resuming: {len(done)} completed rows already in {args.output}", flush=True)

    budget = rexp.Budget(args.max_budget_usd, args.cloud_input_price, args.cloud_output_price)
    engine = Phase4DryRunEngine(args) if args.dry_run else Phase4DirectEngine(args, budget)
    run_id = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    open_mode = "a" if (args.resume and os.path.exists(args.output)) else "w"
    total_planned = len(baselines) * len(items)
    completed = len(done)
    with open(args.output, open_mode, encoding="utf-8") as out_f:
        for b in baselines:
            for it in items:
                if (b, it["id"]) in done:
                    continue
                try:
                    rec = engine.run_phase4(it, b)
                except rexp.BudgetExceeded as e:
                    print(f"BUDGET STOP at {b}/{it['id']}: {e}", file=sys.stderr, flush=True)
                    return 2
                except Exception as e:
                    rec = rexp.empty_record()
                    rec["error"] = f"{type(e).__name__}: {e}"
                    rec["ner_ms"] = 0.0
                    rec["regex_replacements"] = 0
                    rec["ner_replacements"] = 0
                    rec["gate_active"] = False
                    rec["payload_altered"] = False
                    rec["masked_items"] = []
                    rec["rehydrated"] = False
                    rec["cloud_payload_text"] = ""

                sens = it.get("sensitive_tokens") or []
                leaked = rexp.find_pii("\n".join(rec["cloud_payloads"]), sens) if sens else []
                row = {
                    "run_id": run_id,
                    "timestamp": _dt.datetime.now(_dt.timezone.utc).isoformat(),
                    "mode": engine.name,
                    "simulated": bool(args.dry_run),
                    "baseline": b,
                    "threshold": None,
                    "local_model": args.local_model,
                    "cloud_model": args.openrouter_model,
                    "ner_model": args.ner_model,
                    "item_id": it["id"],
                    "category": it["category"],
                    "split": it.get("split"),
                    "difficulty": it.get("difficulty"),
                    "payload_source": "direct" if not args.dry_run else "simulated",
                    "sensitive_token_count": len(sens),
                    "pii_leaked": bool(leaked),
                    "pii_leaked_tokens": leaked,
                    **rec,
                }
                out_f.write(json.dumps(row, ensure_ascii=False) + "\n")
                out_f.flush()
                completed += 1
                if completed % 10 == 0 or rec.get("error"):
                    print(
                        f"[{completed}/{total_planned}] {b} {it['id']} "
                        f"cost=${budget.spent:.4f} ms={rec.get('total_ms', 0):.0f} "
                        f"ner_ms={rec.get('ner_ms', 0):.1f} leak={len(leaked)} "
                        f"err={rec.get('error')}",
                        flush=True,
                    )
    print(f"DONE {completed}/{total_planned} rows. Total spend: ${budget.spent:.4f}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
