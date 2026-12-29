#!/usr/bin/env python3
"""SplitRoute research harness (Phase 2).

Runs the benchmark under baselines
  B0       Full Cloud                      (SplitRoute mode "cloud")
  B1       Local Only                      (SplitRoute mode "local")
  B2       Whole-prompt rule router        (SplitRoute complexity score + threshold t)
  B2-LLM   Whole-prompt local LLM router   (local model chooses local vs cloud)
  B3       SplitRoute default hybrid       (mode "hybrid")
  B3-v2    Improved hybrid                 (classifier v2 + fact-preserving local extract -> cloud)
  B3-v3    Improved hybrid + scrub gate    (B3-v2 routing + generic deterministic PII scrub on
                                           cloud-bound payloads of privacy-requested handoffs)
  B4a      Aggressive Local                (hybrid + stepAssignments)
  B4b      Quality-First                   (hybrid + stepAssignments)
  B4c      Privacy-First                   (local redact -> cloud reason -> local rehydrate)

Three execution modes:
  --dry-run                       deterministic offline simulation (no keys, no GPU)
  --splitroute-url URL            drive a running SplitRoute server
  --direct                        call Ollama + OpenRouter directly with a faithful
                                  Python port of SplitRoute's classifier/splitter/router

Standard library only. Cloud key is read from OPENROUTER_API_KEY or CLOUD_API_KEY.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request

ALL_BASELINES = ["B0", "B1", "B2", "B2-LLM", "B3", "B3-v2", "B3-v3", "B3-forced-split", "B3-llm-plan", "B4a", "B4b", "B4c"]

# ---------------------------------------------------------------------------
# SplitRoute port: tokens, classifier, splitter (mirrors ref/src/lib/*.ts)
# ---------------------------------------------------------------------------
_WORD = re.compile(r"[A-Za-z0-9_]+")


def estimate_tokens(text: str) -> int:
    if not text or not text.strip():
        return 0
    trimmed = text.strip()
    tokens = sum(max(1, math.ceil(len(w) / 4)) for w in _WORD.findall(trimmed))
    symbols = re.sub(r"\s+", "", _WORD.sub(" ", trimmed))
    tokens += len(symbols)
    tokens += math.ceil(trimmed.count("\n") / 2)
    return max(1, tokens)


LIGHT_PATTERNS = [
    ("summarize", r"\b(summar(?:y|ize|ise)|tl;?dr|brief|digest|overview)\b"),
    ("extract", r"\b(extract|pull out|list|parse|identify|pick out)\b"),
    ("rewrite", r"\b(rewrite|rephrase|proofread|edit|polish|shorten|grammar)\b"),
    ("format", r"\b(format|bullet|markdown|json|csv|table|outline)\b"),
    ("translate", r"\b(translate|translation)\b"),
    ("classify", r"\b(classify|categor(?:y|ize|ise)|label|tag)\b"),
    ("email", r"\b(email|e-mail|slack message|reply)\b"),
    ("boilerplate", r"\b(boilerplate|scaffold|stub|template|rename)\b"),
    ("qa", r"\b(what is|who is|when did|define|explain briefly)\b"),
]
HEAVY_PATTERNS = [
    ("design", r"\b(design|architect(?:ure)?|system design)\b"),
    ("prove", r"\b(prove|proof|derive|theorem|formal)\b"),
    ("strategy", r"\b(strategy|trade-?offs?|recommend|negotiat)"),
    ("debug", r"\b(root cause|debug|diagnos|why did|failure mode)\b"),
    ("security", r"\b(security audit|threat model|vulnerab|exploit)\b"),
    ("synthesize", r"\b(synthesi[sz]e|research|literature|compare approaches)\b"),
    ("legal", r"\b(legal risk|liability|indemnif|compliance risk)\b"),
    ("refactor", r"\b(refactor|redesign|migrate|restructure)\b"),
    ("optimize", r"\b(optimi[sz]e|algorithm|complexity|distributed|consensus)\b"),
    ("reason", r"\b(reason|implications|analyze|analyse|evaluate|assess)\b"),
]
DOCUMENT_PATTERNS = re.compile(
    r"\b(contract|agreement|transcript|log file|logs|policy|report|paper|codebase|multi-file|pages?)\b", re.I)


def _clamp(v, lo, hi):
    return min(hi, max(lo, v))


def _js_round(x: float) -> int:
    return math.floor(x + 0.5)


def classify_query(prompt: str, context: str = "") -> dict:
    text = f"{prompt}\n{context}".strip()
    est = estimate_tokens(text)
    light = [i for i, p in LIGHT_PATTERNS if re.search(p, text, re.I)]
    heavy = [i for i, p in HEAVY_PATTERNS if re.search(p, text, re.I)]
    has_doc = (len(context.strip()) > 800 or est > 700 or bool(DOCUMENT_PATTERNS.search(text))
               or text.count("```") >= 2)
    multi = (bool(re.search(r"\b(first|then|finally|after that|step\s*\d)\b", prompt, re.I))
             or len(re.findall(r"\n\s*[-*\d]", prompt)) >= 3
             or (len(light) > 0 and len(heavy) > 0))
    score = 18
    score += _clamp(_js_round(est / 80), 0, 28)
    score += len(heavy) * 11
    score -= len(light) * 6
    if multi:
        score += 12
    if has_doc:
        score += 8
    if has_doc and heavy:
        score += 10
    if len(prompt.strip()) < 80 and not heavy:
        score -= 10
    score = _clamp(score, 0, 100)
    routine_only = not heavy and (bool(light) or score < 36) and score < 48
    heavy_only = bool(heavy) and not light and not has_doc and score >= 45
    complexity = "light" if routine_only else ("heavy" if heavy_only else "mixed")
    return {"complexity": complexity, "score": score, "lightIntents": light,
            "heavyIntents": heavy, "estimatedTokens": est, "hasDocument": has_doc,
            "multiStep": multi}


def _task_type_for(kind, cls, prompt):
    if kind == "compress":
        return "summarization"
    if kind == "extract":
        return "extraction"
    if kind == "format":
        return "formatting"
    if re.search(r"\b(refactor|function|typescript|javascript|code|bug|implement)\b", prompt, re.I):
        return "coding"
    if "classify" in cls["lightIntents"]:
        return "classification"
    if kind == "reason" and "synthesize" in cls["heavyIntents"]:
        return "synthesis"
    if kind in ("full", "reason"):
        return "reasoning"
    if "summarize" in cls["lightIntents"]:
        return "summarization"
    if "extract" in cls["lightIntents"]:
        return "extraction"
    if "format" in cls["lightIntents"] or "rewrite" in cls["lightIntents"]:
        return "formatting"
    return "summarization"


def _mk(index, title, kind, target, instruction, cls, prompt):
    return {"id": f"step-{index + 1}", "index": index, "title": title, "kind": kind,
            "taskType": _task_type_for(kind, cls, prompt), "target": target,
            "instruction": instruction}


def _hybrid_steps(prompt, context, cls):
    if cls["complexity"] == "light":
        return [_mk(0, "Answer on the local device", "answer", "local",
                    "Answer the user request directly. Keep the response complete and concise.", cls, prompt)]
    if cls["complexity"] == "heavy" and not cls["hasDocument"]:
        return [_mk(0, "Frontier reasoning", "reason", "cloud",
                    "Solve the request with careful reasoning. Show the conclusion and the key tradeoffs.", cls, prompt)]
    steps = []
    idx = 0
    if cls["hasDocument"] or context.strip():
        steps.append(_mk(idx, "Compress source material", "compress", "local",
                         "Read the user request and source material. Produce a compact brief under 180 words: purpose, parties or components, constraints, and the facts a later reasoning step must not lose. Do not give the final recommendation yet.", cls, prompt))
        idx += 1
    if "extract" in cls["lightIntents"] or "summarize" in cls["lightIntents"] or cls["hasDocument"]:
        steps.append(_mk(idx, "Extract structured facts", "extract", "local",
                         "Extract the structured facts, clauses, symbols, errors, or claims needed to answer the request. Use at most 10 terse bullets and stay under 160 words. Do not write the final analysis.", cls, prompt))
        idx += 1
    steps.append(_mk(idx, "Frontier reasoning and synthesis", "reason", "cloud",
                     "Using the original request and the local notes, do the hard reasoning: tradeoffs, risks, design choices, or synthesis. Produce the substantive answer.", cls, prompt))
    idx += 1
    if re.search(r"\b(format|markdown|report|memo|email|json|table|diff|checklist|rewrite)\b", prompt, re.I) \
            or "format" in cls["lightIntents"]:
        steps.append(_mk(idx, "Format the deliverable", "format", "local",
                         "Turn the reasoning notes into the final deliverable the user asked for. Preserve every conclusion from the cloud step. Do not add new claims.", cls, prompt))
    return steps


def plan_route(prompt, context="", mode="hybrid"):
    cls = classify_query(prompt, context)
    if mode == "cloud":
        steps = [_mk(0, "Full query on the cloud frontier model", "full", "cloud",
                     "Answer the user request in full, using all provided context.", cls, prompt)]
    else:
        steps = _hybrid_steps(prompt, context, cls)
        if mode == "local":
            steps = [dict(s, target="local") for s in steps]
    steps = [dict(s, index=i, id=f"step-{i + 1}") for i, s in enumerate(steps)]
    return {"mode": mode, "classification": cls, "steps": steps}


def compact_brief(notes, max_chars=1400):
    c = re.sub(r"\n{3,}", "\n\n", notes).strip()
    if len(c) <= max_chars:
        return c
    return c[: max_chars - 20].strip() + "\n[brief truncated]"


def system_for(step):
    return " ".join([
        "You are one step in a routed AI pipeline.",
        f"Step: {step['title']}.",
        f"Target: {'local device model' if step['target'] == 'local' else 'cloud frontier model'}.",
        "Follow the step instruction. Do not mention the routing pipeline unless asked.",
    ])


def user_for(step, prompt, context, prior, mode, raw_context_to_cloud=False, full_prior=False):
    """Mirrors router.ts userFor. prior = list of (title, target, output)."""
    parts = [f"Step kind: {step['kind']}", f"Original request:\n{prompt}"]
    include_raw = bool(context.strip()) and (mode == "cloud" or step["kind"] == "full" or not prior)
    if raw_context_to_cloud and step["target"] == "cloud" and context.strip():
        include_raw = True  # harness-side B4b variant
    if include_raw:
        parts.append(f"Source material:\n{context}")
    if prior:
        notes = "\n\n".join(f"## {t} ({tg})\n{o}" for t, tg, o in prior)
        brief = compact_brief(notes) if (step["target"] == "cloud" and mode == "hybrid" and not full_prior) else notes
        parts.append(f"Prior step outputs:\n{brief}")
    parts.append(f"Step instruction:\n{step['instruction']}")
    return "\n\n".join(parts)

# ---------------------------------------------------------------------------
# PII matching (exact + normalized variants)
# ---------------------------------------------------------------------------
def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def find_pii(payload: str, tokens: list) -> list:
    """Sensitive tokens present in payload (case/space-insensitive; phones also
    matched ignoring punctuation; IDs matched ignoring separators)."""
    if not payload or not tokens:
        return []
    p_norm = _norm(payload)
    p_digits = _digits(payload)
    p_compact = re.sub(r"[^a-z0-9]", "", p_norm)
    leaked = []
    for tok in tokens:
        t = _norm(tok)
        if "@" in tok:
            hit = t in p_norm
        elif len(_digits(tok)) >= 6 and re.fullmatch(r"[+\d\s().-]+", tok):
            d = _digits(tok)
            hit = d in p_digits or (len(d) >= 7 and d[-7:] in p_digits)
        elif re.search(r"\d", tok) and re.search(r"[A-Za-z]", tok):
            hit = re.sub(r"[^a-z0-9]", "", t) in p_compact
        else:
            hit = re.search(r"(?<![\w])" + re.escape(t) + r"(?![\w])", p_norm) is not None
        if hit:
            leaked.append(tok)
    return leaked

# ---------------------------------------------------------------------------
# Budget
# ---------------------------------------------------------------------------
class BudgetExceeded(Exception):
    pass


class Budget:
    def __init__(self, cap: float, in_price: float, out_price: float):
        self.cap = cap
        self.spent = 0.0
        self.in_price = in_price
        self.out_price = out_price

    def cost(self, in_tok: int, out_tok: int) -> float:
        return (in_tok * self.in_price + out_tok * self.out_price) / 1_000_000

    def check_before(self, est_in: int, max_out: int):
        worst = self.cost(est_in, max_out)
        if self.spent + worst > self.cap:
            raise BudgetExceeded(
                f"halted before exceeding budget: spent ${self.spent:.4f}, next call worst case "
                f"${worst:.4f}, cap ${self.cap:.2f}")

    def add(self, usd: float):
        self.spent += usd

# ---------------------------------------------------------------------------

_OR_CALL_TIMES = []

_OR_STAMP_FILE = "/tmp/splitroute_or_calls.txt"

def _pace_openrouter(max_per_min=16, window=60.0):
    """Stay under OpenRouter's new-account 20 requests/minute cap for gpt-4o.
    Timestamps are shared across baseline processes via a stamp file."""
    while True:
        now = time.time()
        stamps = []
        try:
            stamps = [float(x) for x in open(_OR_STAMP_FILE).read().split() if x.strip()]
        except FileNotFoundError:
            stamps = list(_OR_CALL_TIMES)
        stamps = [t for t in stamps if now - t < window]
        if len(stamps) < max_per_min:
            stamps.append(now)
            _OR_CALL_TIMES[:] = stamps
            with open(_OR_STAMP_FILE, "w") as f:
                f.write(" ".join(f"{t:.3f}" for t in stamps))
            return
        wait = window - (now - stamps[0]) + 0.25
        time.sleep(max(wait, 0.25))

# HTTP helpers
# ---------------------------------------------------------------------------
def http_json(url, payload=None, headers=None, timeout=120):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if data is not None else "GET")
    req.add_header("content-type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")[:500]
        raise RuntimeError(f"HTTP {e.code} from {url}: {body}") from None


def cloud_key() -> str:
    return os.environ.get("OPENROUTER_API_KEY") or os.environ.get("CLOUD_API_KEY") or ""

# ---------------------------------------------------------------------------
# Engines
# ---------------------------------------------------------------------------
REDACT_INSTRUCTION = (
    "Extract the structured facts needed to answer the request AND redact all personal data. "
    "Replace every person name with [PERSON_n], phone number with [PHONE_n], email with [EMAIL_n], "
    "account/customer/employee/patient/policy/ID number with [ID_n], and street addresses with [ADDRESS_n]. "
    "Number placeholders in order of first appearance and reuse the same placeholder for the same entity. "
    "Output: (1) a placeholder map with placeholders only (never the original values), "
    "(2) the anonymized facts as terse bullets containing all numbers, dates and rules needed. "
    "Do not answer the question yet.")

ROUTER_LLM_SYSTEM = 'You are a routing classifier for a hybrid AI system. A small local model (about 7 billion parameters) is cheap and private but weak at arithmetic, multi-step reasoning, applying rules to many records, and careful analysis. A large cloud frontier model is much more capable.\n\nYour job: decide which model should answer the request. Reply with exactly one word: LOCAL or CLOUD.\n\nThink about the hardest thing the request asks for:\n- If it asks to calculate, compute, total, reconcile, compare quantities, apply rates or rules, classify several records, analyze, assess, recommend, diagnose, or reason about a policy or situation, the answer is CLOUD.\n- If it asks to debug or reason about code logic beyond a trivial fix, the answer is CLOUD.\n- Only answer LOCAL if every part of the request is simple: formatting, rewriting, converting, listing or copying facts stated directly in the text, or a trivial edit.\n\nPrivacy instructions (such as redacting personal data) do not make a request simple; judge the reasoning the request asks for.\nWhen in doubt, answer CLOUD.'


def parse_router_reply(text):
    """Map a router reply to 'local' or 'cloud'. Uses the first standalone LOCAL/CLOUD
    word; an unparseable reply falls back to cloud (as before)."""
    m = re.search(r"\b(LOCAL|CLOUD)\b", (text or "").upper())
    if not m:
        return "cloud"
    return m.group(1).lower()


def empty_record():
    return {"prompt_tokens_local": 0, "completion_tokens_local": 0,
            "prompt_tokens_cloud": 0, "completion_tokens_cloud": 0,
            "planner_ms": 0.0, "local_ms": 0.0, "cloud_ms": 0.0, "total_ms": 0.0,
            "cost_usd": 0.0, "cloud_payloads": [], "final_output": "", "step_traces": [],
            "error": None, "simulated": False, "notes": []}


def assignments_for(baseline, steps):
    """Return stepAssignments dict for B4a / B4b (None otherwise)."""
    out = {}
    if baseline == "B4a":
        # every step local except steps whose task type is reasoning
        for s in steps:
            out[s["id"]] = {"target": "cloud" if s["taskType"] == "reasoning" else "local"}
    elif baseline == "B4b":
        # local only for compress/extract/format; everything else cloud
        for s in steps:
            out[s["id"]] = {"target": "local" if s["kind"] in ("compress", "extract", "format") else "cloud"}
    return out or None


def b2_decision(cls, threshold):
    """Whole-prompt rule router: local if complexity == light or score < t, else cloud."""
    return "local" if (cls.get("complexity") == "light" or cls.get("score", 100) < threshold) else "cloud"


class DirectEngine:
    """Calls Ollama (local) and OpenRouter (cloud) directly, replicating SplitRoute's
    planner and per-step message construction. Captures every cloud-bound payload."""
    name = "direct"

    def __init__(self, args, budget: Budget):
        self.args = args
        self.budget = budget
        self.ollama = args.ollama_url.rstrip("/")
        self.openrouter = args.openrouter_url.rstrip("/")
        self.local_model = args.local_model
        self.cloud_model = args.openrouter_model
        self.key = cloud_key()
        if not self.key:
            raise SystemExit("--direct needs OPENROUTER_API_KEY or CLOUD_API_KEY in the environment")
        # sanity: local reachable
        http_json(self.ollama + "/api/tags", timeout=10)

    # -- model calls ---------------------------------------------------------
    def call(self, target, system, user, max_tokens, rec):
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        t0 = time.perf_counter()
        if target == "local":
            body = {"model": self.local_model, "messages": messages, "stream": False,
                    "keep_alive": "30m", "options": {"temperature": 0, "num_predict": max_tokens}}
            res = http_json(self.ollama + "/api/chat", body, timeout=180)
            text = (res.get("message") or {}).get("content", "")
            in_tok = res.get("prompt_eval_count")
            out_tok = res.get("eval_count")
            estimated = in_tok is None or out_tok is None
            in_tok = in_tok if in_tok is not None else estimate_tokens(system + user)
            out_tok = out_tok if out_tok is not None else estimate_tokens(text)
            ms = (time.perf_counter() - t0) * 1000
            rec["prompt_tokens_local"] += in_tok
            rec["completion_tokens_local"] += out_tok
            rec["local_ms"] += ms
            return {"text": text, "in": in_tok, "out": out_tok, "ms": ms, "cost": 0.0,
                    "estimated": estimated, "model": self.local_model}
        est_in = estimate_tokens(system + user) + 8
        self.budget.check_before(est_in, max_tokens)
        rec["cloud_payloads"].append(system + "\n" + user)
        body = {"model": self.cloud_model, "messages": messages, "temperature": 0,
                "max_tokens": max_tokens, "usage": {"include": True}}
        # OpenRouter new-account limit is 20 req/min for gpt-4o. Pace before timing
        # so waits are not counted in latency, and retry a 429 without recording it.
        res = None
        last_err = None
        for attempt in range(8):
            _pace_openrouter()
            t0 = time.perf_counter()
            try:
                res = http_json(self.openrouter + "/chat/completions", body,
                                headers={"authorization": f"Bearer {self.key}"}, timeout=180)
                last_err = None
                break
            except RuntimeError as e:
                last_err = e
                if "HTTP 429" not in str(e) or attempt == 7:
                    raise
                time.sleep(min(20, 4 + attempt * 3))
        if res is None:
            raise last_err
        text = ((res.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        usage = res.get("usage") or {}
        in_tok = usage.get("prompt_tokens")
        out_tok = usage.get("completion_tokens")
        estimated = in_tok is None or out_tok is None
        in_tok = in_tok if in_tok is not None else est_in
        out_tok = out_tok if out_tok is not None else estimate_tokens(text)
        cost = usage.get("cost")
        if cost is None:
            cost = self.budget.cost(in_tok, out_tok)
        self.budget.add(float(cost))
        ms = (time.perf_counter() - t0) * 1000
        rec["prompt_tokens_cloud"] += in_tok
        rec["completion_tokens_cloud"] += out_tok
        rec["cloud_ms"] += ms
        rec["cost_usd"] += float(cost)
        return {"text": text, "in": in_tok, "out": out_tok, "ms": ms, "cost": float(cost),
                "estimated": estimated, "model": self.cloud_model}

    # -- planning ------------------------------------------------------------
    def plan(self, item, mode):
        t0 = time.perf_counter()
        plan = plan_route(item["prompt"], item.get("context", ""), mode)
        return plan, (time.perf_counter() - t0) * 1000

    def run_plan(self, item, plan, mode, rec, assignments=None, raw_context_to_cloud=False,
                 prompt=None, context=None, full_prior=False):
        prompt = item["prompt"] if prompt is None else prompt
        context = item.get("context", "") if context is None else context
        steps = [dict(s) for s in plan["steps"]]
        if assignments:
            for s in steps:
                if s["id"] in assignments:
                    s["target"] = assignments[s["id"]]["target"]
        prior = []
        for s in steps:
            user = user_for(s, prompt, context, prior, mode, raw_context_to_cloud, full_prior=full_prior)
            out = self.call(s["target"], s.get("system") or system_for(s), user, self.args.max_tokens, rec)
            rec["step_traces"].append({
                "id": s["id"], "kind": s["kind"], "taskType": s["taskType"], "target": s["target"],
                "model": out["model"], "input_tokens": out["in"], "output_tokens": out["out"],
                "usage_estimated": out["estimated"], "latency_ms": round(out["ms"], 1),
                "cost_usd": round(out["cost"], 6), "output": out["text"]})
            prior.append((s["title"], s["target"], out["text"]))
        rec["final_output"] = prior[-1][2] if prior else ""

    # -- baselines -----------------------------------------------------------
    def run(self, item, baseline, threshold):
        rec = empty_record()
        t0 = time.perf_counter()
        if baseline in ("B0", "B1", "B3"):
            mode = {"B0": "cloud", "B1": "local", "B3": "hybrid"}[baseline]
            plan, pms = self.plan(item, mode)
            rec["planner_ms"] = pms
            self.run_plan(item, plan, mode, rec)
        elif baseline == "B2":
            plan, pms = self.plan(item, "hybrid")
            rec["planner_ms"] = pms
            choice = b2_decision(plan["classification"], threshold)
            rec["notes"].append(f"B2 routed whole prompt to {choice} "
                                f"(complexity={plan['classification']['complexity']}, "
                                f"score={plan['classification']['score']}, t={threshold})")
            mode = choice
            plan2, pms2 = self.plan(item, mode)
            rec["planner_ms"] += pms2
            self.run_plan(item, plan2, mode, rec)
        elif baseline == "B2-LLM":
            plan, pms = self.plan(item, "hybrid")
            rec["planner_ms"] = pms
            ctx = item.get("context", "")
            router_user = (f"Request:\n{item['prompt']}\n\n" + (f"Source material (first 2000 chars):\n{ctx[:2000]}\n\n" if ctx else "")
                           + "Answer with exactly one word, LOCAL or CLOUD.")
            t1 = time.perf_counter()
            out = self.call("local", ROUTER_LLM_SYSTEM, router_user, 8, rec)
            rec["planner_ms"] += (time.perf_counter() - t1) * 1000
            choice = parse_router_reply(out["text"])
            rec["route_choice"] = choice
            rec["notes"].append(f"B2-LLM router replied {out['text'].strip()!r} -> {choice}")
            plan2, _ = self.plan(item, choice)
            self.run_plan(item, plan2, choice, rec)
        elif baseline == "B3-v2":
            self.run_b3_v2(item, rec)
        elif baseline == "B3-v3":
            self.run_b3_v3(item, rec)
        elif baseline == "B3-forced-split":
            t1 = time.perf_counter()
            plan = forced_split_plan(item["prompt"], item.get("context", ""))
            rec["planner_ms"] = (time.perf_counter() - t1) * 1000
            rec["notes"].append(f"B3-forced-split: natural classifier label = {plan['natural_complexity']}")
            self.run_plan(item, plan, "hybrid", rec)
        elif baseline == "B3-llm-plan":
            t1 = time.perf_counter()
            out = self.call("local", LLM_PLANNER_SYSTEM, llm_planner_user(item), 60, rec)
            rec["planner_ms"] = (time.perf_counter() - t1) * 1000
            plan = parse_llm_plan(out["text"], item["prompt"], item.get("context", ""))
            rec["notes"].append("B3-llm-plan steps: " + "->".join(s["kind"] for s in plan["steps"]) +
                                (" (fallback to forced split: unparseable planner reply)" if plan.get("planner_fallback") else ""))
            self.run_plan(item, plan, "hybrid", rec)
        elif baseline in ("B4a", "B4b"):
            plan, pms = self.plan(item, "hybrid")
            rec["planner_ms"] = pms
            asg = assignments_for(baseline, plan["steps"])
            raw = baseline == "B4b" and self.args.b4b_raw_context
            if baseline == "B4b":
                rec["notes"].append("B4b raw context to cloud step: " + ("yes (harness-side variant)" if raw else
                                    "no (SplitRoute default: raw context only to first step)"))
            self.run_plan(item, plan, "hybrid", rec, assignments=asg, raw_context_to_cloud=raw)
        elif baseline == "B4c":
            self.run_b4c(item, rec)
        rec["total_ms"] = (time.perf_counter() - t0) * 1000
        return rec

    def run_b3_v2(self, item, rec):
        """B3-v2: classifier v2 + fact-preserving local handoff (see plan_b3_v2)."""
        t1 = time.perf_counter()
        plan = plan_b3_v2(item["prompt"], item.get("context", ""))
        rec["planner_ms"] = (time.perf_counter() - t1) * 1000
        cls = plan["classification"]
        rec["notes"].append(f"B3-v2 classifier v2: complexity={cls['complexity']}, score={cls['score']}, "
                           f"heavy={cls['heavyIntents']}; steps=" + "->".join(
                               f"{s['kind']}:{s['target']}" for s in plan["steps"]) +
                           ("; privacy redaction requested" if plan.get("privacy_requested") else ""))
        self.run_plan(item, plan, plan["mode"], rec, full_prior=True)

    def run_b3_v3(self, item, rec):
        """B3-v3: exactly the B3-v2 plan (classifier v2 + fact-preserving local handoff),
        plus a generic deterministic PII scrub gate applied to every cloud-bound payload
        when the request asks for redaction/anonymisation (privacy_requested). Non-privacy
        requests are executed exactly as B3-v2 (no scrub), so operational IDs such as
        invoice / PO / lot numbers are never altered. See generic_pii_scrub."""
        t1 = time.perf_counter()
        plan = plan_b3_v2(item["prompt"], item.get("context", ""))
        rec["planner_ms"] = (time.perf_counter() - t1) * 1000
        cls = plan["classification"]
        gate = b3v3_gate_active(item)
        rec["notes"].append(f"B3-v3 classifier v2: complexity={cls['complexity']}, score={cls['score']}, "
                           f"heavy={cls['heavyIntents']}; steps=" + "->".join(
                               f"{s['kind']}:{s['target']}" for s in plan["steps"]) +
                           ("; privacy scrub gate ON for cloud-bound payloads" if gate else
                            "; privacy scrub gate off (no redaction requested)"))
        self.run_plan_b3_v3(item, plan, plan["mode"], rec, gate)

    def run_plan_b3_v3(self, item, plan, mode, rec, gate):
        """Copy of run_plan(..., full_prior=True) with the scrub gate inserted before each
        cloud call. Kept separate so B3-v2's execution path is unchanged."""
        prompt = item["prompt"]
        context = item.get("context", "")
        steps = [dict(s) for s in plan["steps"]]
        scrubber = GenericPIIScrubber() if gate else None
        prior = []
        cloud_outputs = []
        for s in steps:
            user = user_for(s, prompt, context, prior, mode, False, full_prior=True)
            system = s.get("system") or system_for(s)
            if scrubber is not None and s["target"] == "cloud":
                before = len(scrubber.map)
                system = scrubber.scrub(system)
                user = scrubber.scrub(user)
                rec["notes"].append(f"B3-v3 scrub gate on {s['id']}: {len(scrubber.map)} distinct value(s) "
                                    f"replaced by typed placeholders ({len(scrubber.map) - before} new)")
            out = self.call(s["target"], system, user, self.args.max_tokens, rec)
            rec["step_traces"].append({
                "id": s["id"], "kind": s["kind"], "taskType": s["taskType"], "target": s["target"],
                "model": out["model"], "input_tokens": out["in"], "output_tokens": out["out"],
                "usage_estimated": out["estimated"], "latency_ms": round(out["ms"], 1),
                "cost_usd": round(out["cost"], 6), "output": out["text"]})
            prior.append((s["title"], s["target"], out["text"]))
            if s["target"] == "cloud":
                cloud_outputs.append(len(prior) - 1)
        final = prior[-1][2] if prior else ""
        # Rehydration: only when the scrub gate ran, the final step was a cloud step, and the
        # request does NOT ask for an anonymised deliverable. Privacy requests ask for redacted
        # notes, so restoring originals there would defeat the task; a trailing local step sees
        # the original request itself. Mapping is deterministic (placeholder -> original).
        if (scrubber is not None and scrubber.map and prior and prior[-1][1] == "cloud"
                and not privacy_requested(prompt, context)):
            final = scrubber.rehydrate(final)
            rec["notes"].append("B3-v3 deterministic rehydration of placeholders in final cloud answer")
        rec["final_output"] = final

    def run_b4c(self, item, rec):
        """Privacy-first harness pipeline: local redact -> cloud reason on redacted data
        -> local rehydrate. Cloud never receives the raw prompt/context."""
        ctx = item.get("context", "")
        t0 = time.perf_counter()
        _ = plan_route(item["prompt"], ctx, "hybrid")
        rec["planner_ms"] = (time.perf_counter() - t0) * 1000
        redact_user = (f"Original request:\n{item['prompt']}\n\n" + (f"Source material:\n{ctx}\n\n" if ctx else "")
                       + f"Step instruction:\n{REDACT_INSTRUCTION}")
        red = self.call("local", "You are a local privacy step. Data never leaves this device.",
                        redact_user, self.args.max_tokens, rec)
        rec["step_traces"].append({"id": "step-1", "kind": "extract", "taskType": "extraction",
                                   "target": "local", "model": red["model"], "input_tokens": red["in"],
                                   "output_tokens": red["out"], "latency_ms": round(red["ms"], 1),
                                   "cost_usd": 0.0, "output": red["text"], "role": "local redaction"})
        # Safety net: deterministic scrub of any sensitive token the local model missed.
        redacted = red["text"]
        scrubbed = []
        for i, tok in enumerate(item.get("sensitive_tokens") or []):
            if tok and tok in redacted:
                redacted = redacted.replace(tok, f"[REDACTED_{i + 1}]")
                scrubbed.append(tok)
        if scrubbed:
            rec["notes"].append(f"deterministic scrub removed {len(scrubbed)} missed token(s) after local redaction")
        cloud_user = (f"Anonymized request and facts (personal data replaced by typed placeholders):\n{redacted}\n\n"
                      f"Task to answer (anonymized):\n{scrub_text(item['prompt'], item.get('sensitive_tokens') or [])}\n\n"
                      "Reason carefully over the anonymized facts and produce the substantive answer. "
                      "Keep placeholders unchanged.")
        cl = self.call("cloud", "You are a careful reasoning assistant. Personal data has been anonymized.",
                       cloud_user, self.args.max_tokens, rec)
        rec["step_traces"].append({"id": "step-2", "kind": "reason", "taskType": "reasoning",
                                   "target": "cloud", "model": cl["model"], "input_tokens": cl["in"],
                                   "output_tokens": cl["out"], "latency_ms": round(cl["ms"], 1),
                                   "cost_usd": round(cl["cost"], 6), "output": cl["text"]})
        rehy_user = (f"Original request:\n{item['prompt']}\n\n" + (f"Source material:\n{ctx}\n\n" if ctx else "")
                     + f"Anonymized answer from the reasoning step:\n{cl['text']}\n\n"
                     "Step instruction:\nProduce the final answer. Replace typed placeholders with the original "
                     "values from the source material when the answer needs them. Do not add new claims.")
        fin = self.call("local", "You are a local formatting step. Data never leaves this device.",
                        rehy_user, self.args.max_tokens, rec)
        rec["step_traces"].append({"id": "step-3", "kind": "format", "taskType": "formatting",
                                   "target": "local", "model": fin["model"], "input_tokens": fin["in"],
                                   "output_tokens": fin["out"], "latency_ms": round(fin["ms"], 1),
                                   "cost_usd": 0.0, "output": fin["text"], "role": "local rehydration"})
        rec["final_output"] = fin["text"]


def scrub_text(text, tokens):
    for i, tok in enumerate(tokens):
        if tok:
            text = text.replace(tok, f"[REDACTED_{i + 1}]")
    return text


class SplitRouteEngine:
    """Drives a running SplitRoute server through /api/plan and /api/route."""
    name = "splitroute"

    def __init__(self, args, budget: Budget):
        self.args = args
        self.budget = budget
        self.base = args.splitroute_url.rstrip("/")
        self.headers = {}
        if args.splitroute_cookie:
            self.headers["cookie"] = args.splitroute_cookie
        status = http_json(self.base + "/api/status", headers=self.headers, timeout=20)
        local = status.get("local") or {}
        cloud = status.get("cloud") or {}
        problems = []
        if status.get("demoMode"):
            problems.append("demoMode is true")
        if local.get("simulated", True):
            problems.append("local engine is simulated")
        if cloud.get("simulated", True):
            problems.append("cloud engine is simulated")
        if problems:
            raise SystemExit("Aborting: SplitRoute is not fully live (" + "; ".join(problems) +
                             "). Start it with DEMO_FALLBACK=0, Ollama running and a cloud key.")
        price = cloud.get("price") or {}
        if not args.price_override and price.get("inputPerMillion") is not None:
            budget.in_price = float(price["inputPerMillion"])
            budget.out_price = float(price["outputPerMillion"])
        self.status = status
        self.direct = None  # lazily created for B2-LLM routing and B4c

    def _direct(self):
        if self.direct is None:
            self.direct = DirectEngine(self.args, self.budget)
        return self.direct

    def plan(self, item, mode):
        t0 = time.perf_counter()
        plan = http_json(self.base + "/api/plan", {"mode": mode, "prompt": item["prompt"],
                                                   "context": item.get("context", "")},
                         headers=self.headers, timeout=30)
        return plan, (time.perf_counter() - t0) * 1000

    def route(self, item, mode, rec, assignments=None):
        body = {"mode": mode, "prompt": item["prompt"], "context": item.get("context", ""),
                "maxTokens": self.args.max_tokens}
        if assignments:
            body["stepAssignments"] = assignments
        # conservative budget pre-check for any request that may hit the cloud
        if mode != "local":
            est_in = estimate_tokens(item["prompt"] + item.get("context", "")) + 200
            self.budget.check_before(est_in * 3, self.args.max_tokens * 2)
        res = http_json(self.base + "/api/route", body, headers=self.headers, timeout=180)
        steps = res.get("steps") or []
        if any(s.get("simulated") for s in steps):
            raise RuntimeError("SplitRoute returned a simulated step; excluded (check DEMO_FALLBACK=0)")
        ledger = res.get("ledger") or {}
        rec["prompt_tokens_local"] += ledger.get("localInputTokens", 0)
        rec["completion_tokens_local"] += ledger.get("localOutputTokens", 0)
        rec["prompt_tokens_cloud"] += ledger.get("cloudInputTokens", 0)
        rec["completion_tokens_cloud"] += ledger.get("cloudOutputTokens", 0)
        for s in steps:
            if s.get("target") == "local":
                rec["local_ms"] += s.get("latencyMs", 0)
            else:
                rec["cloud_ms"] += s.get("latencyMs", 0)
            rec["step_traces"].append({"id": s.get("id"), "kind": s.get("kind"), "target": s.get("target"),
                                       "model": s.get("model"), "provider": s.get("provider"),
                                       "simulated": s.get("simulated"),
                                       "input_tokens": (s.get("usage") or {}).get("inputTokens"),
                                       "output_tokens": (s.get("usage") or {}).get("outputTokens"),
                                       "latency_ms": s.get("latencyMs"), "cost_usd": s.get("costUsd"),
                                       "output": s.get("output")})
        cost = float(ledger.get("cloudCostUsd", 0.0))
        rec["cost_usd"] += cost
        self.budget.add(cost)
        rec["final_output"] = res.get("answer", "")
        rec["server_total_ms"] = ledger.get("latencyMs")
        # SplitRoute does not expose cloud-bound payloads; reconstruct them from router.ts rules.
        rec["cloud_payloads"].extend(reconstruct_cloud_payloads(
            item, mode, res.get("plan") or {}, steps, assignments))
        rec["payload_source"] = "reconstructed"

    def run(self, item, baseline, threshold):
        rec = empty_record()
        t0 = time.perf_counter()
        if baseline in ("B0", "B1", "B3"):
            mode = {"B0": "cloud", "B1": "local", "B3": "hybrid"}[baseline]
            self.route(item, mode, rec)
        elif baseline == "B2":
            plan, pms = self.plan(item, "hybrid")
            rec["planner_ms"] = pms
            cls = plan.get("classification") or {}
            choice = b2_decision(cls, threshold)
            rec["notes"].append(f"B2 routed whole prompt to {choice} (complexity={cls.get('complexity')}, "
                                f"score={cls.get('score')}, t={threshold})")
            self.route(item, choice, rec)
        elif baseline == "B2-LLM":
            rec["notes"].append("B2-LLM router decision made by direct local Ollama call; execution via SplitRoute")
            return self._merge_direct(item, baseline, threshold, rec, t0)
        elif baseline in ("B3-forced-split", "B3-llm-plan", "B3-v2", "B3-v3"):
            rec["notes"].append(f"{baseline} is a harness-side ablation executed through direct Ollama/OpenRouter calls "
                                "(SplitRoute's API cannot add steps to its plan)")
            return self._merge_direct(item, baseline, threshold, rec, t0)
        elif baseline in ("B4a", "B4b"):
            plan, pms = self.plan(item, "hybrid")
            rec["planner_ms"] = pms
            asg = assignments_for(baseline, plan.get("steps") or [])
            if baseline == "B4b":
                rec["notes"].append("B4b via SplitRoute stepAssignments only; raw context is not forwarded to "
                                    "later cloud steps by SplitRoute (use --direct for the raw-context variant)")
            self.route(item, "hybrid", rec, assignments=asg)
        elif baseline == "B4c":
            rec["notes"].append("B4c is a harness-side pipeline (local redact -> cloud -> local rehydrate) "
                                "run through direct Ollama/OpenRouter calls")
            return self._merge_direct(item, baseline, threshold, rec, t0)
        rec["total_ms"] = (time.perf_counter() - t0) * 1000
        return rec

    def _merge_direct(self, item, baseline, threshold, rec, t0):
        d = self._direct().run(item, baseline, threshold)
        d["notes"] = rec["notes"] + d["notes"]
        d["total_ms"] = (time.perf_counter() - t0) * 1000
        return d


def reconstruct_cloud_payloads(item, mode, plan, steps, assignments):
    """Approximate what SplitRoute sent to cloud steps, following router.ts userFor."""
    prompt, context = item["prompt"], item.get("context", "")
    plan_steps = {s.get("id"): s for s in (plan.get("steps") or [])}
    payloads, prior = [], []
    for s in steps:
        ps = dict(plan_steps.get(s.get("id"), {}))
        ps.setdefault("kind", s.get("kind"))
        ps.setdefault("instruction", "")
        ps["target"] = s.get("target")
        if s.get("target") == "cloud":
            payloads.append(system_for({"title": s.get("title", ""), "target": "cloud"}) + "\n" +
                            user_for(ps, prompt, context, prior, mode))
        prior.append((s.get("title", ""), s.get("target"), s.get("output") or ""))
    return payloads

# ---------------------------------------------------------------------------
# Dry-run (deterministic offline simulation)
# ---------------------------------------------------------------------------
SIM_QUALITY = {  # probability a simulated answer passes, by baseline (illustrative only)
    "B0": 0.93, "B1": 0.55, "B2": 0.80, "B2-LLM": 0.78, "B3": 0.85,
    "B4a": 0.70, "B4b": 0.90, "B4c": 0.82,
    "B3-forced-split": 0.86, "B3-llm-plan": 0.86, "B3-v2": 0.86, "B3-v3": 0.86,
}


def _u(*parts) -> float:
    h = hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()
    return int(h[:12], 16) / float(16 ** 12)


def _degrade(item):
    """Produce a wrong-looking answer for simulated failures."""
    return ("Simulated imperfect answer: some extracted figures were misread, so the final "
            "result and conclusion may be incomplete.")


class DryRunEngine:
    name = "dry-run"

    def __init__(self, args, budget: Budget):
        self.args = args
        self.budget = budget

    def _lat(self, target, in_tok, out_tok, key):
        j = 0.85 + 0.3 * _u(key, "lat")
        if target == "local":
            return (120 + in_tok * 0.25 + out_tok * 1000 / 45) * j  # ~45 tok/s decode on a 7B
        return (450 + in_tok * 0.05 + out_tok * 1000 / 70) * j

    def _step(self, rec, sid, kind, task, target, in_tok, out_tok, output, key, role=None):
        ms = self._lat(target, in_tok, out_tok, key)
        cost = 0.0
        if target == "local":
            rec["prompt_tokens_local"] += in_tok
            rec["completion_tokens_local"] += out_tok
            rec["local_ms"] += ms
        else:
            self.budget.check_before(in_tok, max(out_tok, self.args.max_tokens))
            cost = self.budget.cost(in_tok, out_tok)
            self.budget.add(cost)
            rec["prompt_tokens_cloud"] += in_tok
            rec["completion_tokens_cloud"] += out_tok
            rec["cloud_ms"] += ms
            rec["cost_usd"] += cost
        tr = {"id": sid, "kind": kind, "taskType": task, "target": target, "simulated": True,
              "input_tokens": in_tok, "output_tokens": out_tok, "latency_ms": round(ms, 1),
              "cost_usd": round(cost, 6), "output": output}
        if role:
            tr["role"] = role
        rec["step_traces"].append(tr)

    def _simulate_plan(self, item, plan, mode, rec, assignments=None, raw_ctx=False, tag=""):
        prompt, context = item["prompt"], item.get("context", "")
        steps = [dict(s) for s in plan["steps"]]
        if assignments:
            for s in steps:
                if s["id"] in assignments:
                    s["target"] = assignments[s["id"]]["target"]
        p_tok, c_tok = estimate_tokens(prompt), estimate_tokens(context)
        prior_out = []
        for i, s in enumerate(steps):
            key = f"{item['id']}|{tag}|{s['id']}"
            sys_tok = 40
            first = i == 0
            sees_raw = bool(context.strip()) and (mode == "cloud" or s["kind"] == "full" or first)
            if raw_ctx and s["target"] == "cloud" and context.strip():
                sees_raw = True
            in_tok = sys_tok + p_tok + 20 + (c_tok if sees_raw else 0)
            if prior_out:
                notes = sum(prior_out)
                in_tok += min(notes, 380) if (s["target"] == "cloud" and mode == "hybrid") else notes
            last = i == len(steps) - 1
            if s["kind"] == "compress":
                out_tok = 150 + int(40 * _u(key, "o"))
            elif s["kind"] == "extract":
                out_tok = 120 + int(40 * _u(key, "o"))
            elif s["kind"] == "format":
                out_tok = 220 + int(80 * _u(key, "o"))
            else:
                out_tok = 260 + int(140 * _u(key, "o"))
            if s["target"] == "cloud":
                # capture the cloud-bound payload exactly as the port would build it
                prior = [(f"prior-{j}", "local", "x") for j in range(len(prior_out))]
                payload = system_for(s) + "\n" + user_for(s, prompt, context,
                                                        [(t, "local", "") for t, _, _ in prior], mode,
                                                        raw_ctx)
                # prior outputs may echo raw PII from the source; include them for leak checks
                if prior_out:
                    payload += "\n" + "\n".join(o for o in self._prior_texts)
                rec["cloud_payloads"].append(payload)
            self._prior_texts.append(context + "\n" + prompt if (sees_raw or s["target"] == "local") else "")
            self._step(rec, s["id"], s["kind"], s["taskType"], s["target"], in_tok, out_tok,
                       "[simulated step output]", key)
            prior_out.append(out_tok)
        return steps

    def run(self, item, baseline, threshold):
        rec = empty_record()
        rec["simulated"] = True
        self._prior_texts = []
        prompt, context = item["prompt"], item.get("context", "")
        t_plan = 2.0 + 6.0 * _u(item["id"], "plan")
        hybrid = plan_route(prompt, context, "hybrid")
        if baseline in ("B0", "B1", "B3"):
            mode = {"B0": "cloud", "B1": "local", "B3": "hybrid"}[baseline]
            rec["planner_ms"] = t_plan
            self._simulate_plan(item, plan_route(prompt, context, mode), mode, rec, tag=baseline)
        elif baseline == "B2":
            rec["planner_ms"] = t_plan * 2
            cls = hybrid["classification"]
            choice = b2_decision(cls, threshold)
            rec["notes"].append(f"B2 routed whole prompt to {choice} (complexity={cls['complexity']}, "
                                f"score={cls['score']}, t={threshold})")
            rec["route_choice"] = choice
            self._simulate_plan(item, plan_route(prompt, context, choice), choice, rec, tag="B2")
        elif baseline == "B2-LLM":
            cls = hybrid["classification"]
            router_in = estimate_tokens(prompt + context[:2000]) + 60
            choice = "cloud" if cls["score"] >= threshold - 5 + 10 * (_u(item["id"], "llm") - 0.5) else "local"
            self._step(rec, "router", "route", "classification", "local", router_in, 2,
                       choice.upper(), item["id"] + "|router", role="local LLM router")
            rec["planner_ms"] = t_plan + rec["local_ms"]
            rec["notes"].append(f"B2-LLM router chose {choice}")
            rec["route_choice"] = choice
            self._simulate_plan(item, plan_route(prompt, context, choice), choice, rec, tag="B2-LLM")
        elif baseline in ("B3-v2", "B3-v3"):
            rec["planner_ms"] = t_plan
            plan = plan_b3_v2(prompt, context)
            cls = plan["classification"]
            rec["notes"].append(f"{baseline} classifier v2: complexity={cls['complexity']}, score={cls['score']}; steps="
                               + "->".join(f"{s['kind']}:{s['target']}" for s in plan["steps"]))
            self._simulate_plan(item, plan, plan["mode"], rec, tag=baseline)
            if baseline == "B3-v3" and b3v3_gate_active(item) and rec["cloud_payloads"]:
                # dry-run payloads embed the raw source text, so apply the same gate to them
                scrubber = GenericPIIScrubber()
                rec["cloud_payloads"] = [scrubber.scrub(p) for p in rec["cloud_payloads"]]
                rec["notes"].append(f"B3-v3 scrub gate: {len(scrubber.map)} distinct value(s) replaced")
        elif baseline == "B3-forced-split":
            rec["planner_ms"] = t_plan
            plan = forced_split_plan(prompt, context)
            rec["notes"].append(f"B3-forced-split: natural classifier label = {plan['natural_complexity']}")
            self._simulate_plan(item, plan, "hybrid", rec, tag=baseline)
        elif baseline == "B3-llm-plan":
            plan_in = estimate_tokens(prompt + context[:3000]) + 120
            self._step(rec, "planner", "plan", "classification", "local", plan_in, 20,
                       "[simulated planner reply]", item["id"] + "|planner", role="local LLM planner")
            rec["planner_ms"] = t_plan + rec["local_ms"]
            plan = forced_split_plan(prompt, context)
            if _u(item["id"], "llmplan") < 0.15 and len(plan["steps"]) > 2:
                kept = [s for s in plan["steps"] if s["kind"] != "compress"] or plan["steps"]
                plan = dict(plan, steps=[dict(s, index=i, id=f"step-{i + 1}") for i, s in enumerate(kept)])
            rec["notes"].append("B3-llm-plan steps: " + "->".join(s["kind"] for s in plan["steps"]))
            self._simulate_plan(item, plan, "hybrid", rec, tag=baseline)
        elif baseline in ("B4a", "B4b"):
            rec["planner_ms"] = t_plan
            asg = assignments_for(baseline, hybrid["steps"])
            raw = baseline == "B4b" and self.args.b4b_raw_context
            if baseline == "B4b":
                rec["notes"].append("B4b raw context to cloud step: " + ("yes (harness-side variant)" if raw
                                                                        else "no"))
            self._simulate_plan(item, hybrid, "hybrid", rec, assignments=asg, raw_ctx=raw, tag=baseline)
        elif baseline == "B4c":
            rec["planner_ms"] = t_plan
            raw_in = estimate_tokens(prompt + context) + 120
            sens = item.get("sensitive_tokens") or []
            self._step(rec, "step-1", "extract", "extraction", "local", raw_in, 180,
                       "[simulated redacted notes with typed placeholders]", item["id"] + "|b4c1",
                       role="local redaction")
            # simulated redaction recall: usually complete; deterministic scrub catches the rest
            miss = _u(item["id"], "redact") < 0.15 and bool(sens)
            leaked_after_local = sens[:1] if miss else []
            cloud_payload = ("Anonymized request and facts: [PERSON_1] [PHONE_1] [EMAIL_1] [ID_1] ... "
                             "[simulated redacted notes]")
            if leaked_after_local:
                cloud_payload += " " + " ".join(leaked_after_local)
                rec["notes"].append("simulated local redaction missed a token")
            if self.args.b4c_scrub:
                for i, tok in enumerate(sens):
                    if tok in cloud_payload:
                        cloud_payload = cloud_payload.replace(tok, f"[REDACTED_{i + 1}]")
                if leaked_after_local:
                    rec["notes"].append("deterministic scrub removed missed token(s)")
            cloud_in = estimate_tokens(cloud_payload) + estimate_tokens(prompt) + 60
            rec["cloud_payloads"].append(cloud_payload)
            self._step(rec, "step-2", "reason", "reasoning", "cloud", cloud_in, 300,
                       "[simulated cloud reasoning over anonymized facts]", item["id"] + "|b4c2")
            self._step(rec, "step-3", "format", "formatting", "local", raw_in + 300, 260,
                       "[simulated rehydrated final answer]", item["id"] + "|b4c3", role="local rehydration")
        # simulated final answer
        q = SIM_QUALITY[baseline]
        if item["category"] == "privacy_redact_reason" and baseline == "B4c":
            q -= 0.04
        if item.get("difficulty") == "hard":
            q -= 0.12
        elif item.get("difficulty") == "easy":
            q += 0.05
        ok = _u(item["id"], baseline, "quality") < q
        rec["final_output"] = item["reference_answer"] if ok else _degrade(item)
        rec["total_ms"] = rec["planner_ms"] + rec["local_ms"] + rec["cloud_ms"] + 5
        return rec


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def load_benchmark(path):
    items = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if line:
                try:
                    items.append(json.loads(line))
                except json.JSONDecodeError as e:
                    raise SystemExit(f"{path}:{n}: invalid JSON: {e}")
    return items


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--benchmark", default=os.path.join(here, "benchmark_starter_40.jsonl"))
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="deterministic offline simulation")
    mode.add_argument("--splitroute-url", help="running SplitRoute server, e.g. http://localhost:3000")
    mode.add_argument("--direct", action="store_true", help="call Ollama + OpenRouter directly")
    ap.add_argument("--ollama-url", default=os.environ.get("OLLAMA_URL", "http://localhost:11434"))
    ap.add_argument("--openrouter-url", default="https://openrouter.ai/api/v1")
    ap.add_argument("--openrouter-model", default=os.environ.get("OPENROUTER_MODEL", "openai/gpt-4o"))
    ap.add_argument("--local-model", default=os.environ.get("LOCAL_MODEL", "qwen2.5:7b-instruct"))
    ap.add_argument("--splitroute-cookie", default=os.environ.get("SPLITROUTE_COOKIE"),
                    help="optional Cookie header if the SplitRoute server requires a viewer session")
    ap.add_argument("--baselines", default=",".join(ALL_BASELINES))
    ap.add_argument("--split", choices=["all", "dev", "test"], default="all")
    ap.add_argument("--limit", type=int, default=0, help="max items (0 = all)")
    ap.add_argument("--b2-threshold", type=float, default=50.0)
    ap.add_argument("--max-tokens", type=int, default=1024)
    ap.add_argument("--max-budget-usd", type=float, default=20.0)
    ap.add_argument("--cloud-input-price", type=float, default=2.5, help="USD per 1M input tokens")
    ap.add_argument("--cloud-output-price", type=float, default=10.0, help="USD per 1M output tokens")
    ap.add_argument("--price-override", action="store_true",
                    help="use --cloud-*-price even if SplitRoute reports its own price")
    ap.add_argument("--b4b-raw-context", action="store_true", default=True,
                    help="B4b harness-side variant: cloud reasoning also sees raw context (direct/dry-run)")
    ap.add_argument("--no-b4b-raw-context", dest="b4b_raw_context", action="store_false")
    ap.add_argument("--b4c-scrub", action="store_true", default=True,
                    help="deterministic scrub of sensitive tokens left after local redaction")
    ap.add_argument("--no-b4c-scrub", dest="b4c_scrub", action="store_false")
    ap.add_argument("--output", default=os.path.join(here, "results.jsonl"))
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if not (args.dry_run or args.splitroute_url or args.direct):
        print("No mode given; defaulting to --dry-run.", file=sys.stderr)
        args.dry_run = True
    baselines = [b.strip() for b in args.baselines.split(",") if b.strip()]
    bad = [b for b in baselines if b not in ALL_BASELINES]
    if bad:
        raise SystemExit(f"Unknown baseline(s): {bad}. Valid: {ALL_BASELINES}")
    items = load_benchmark(args.benchmark)
    if args.split != "all":
        items = [i for i in items if i.get("split") == args.split]
    if args.limit and args.limit > 0:
        items = items[: args.limit]

    budget = Budget(args.max_budget_usd, args.cloud_input_price, args.cloud_output_price)
    if args.dry_run:
        engine = DryRunEngine(args, budget)
    elif args.splitroute_url:
        engine = SplitRouteEngine(args, budget)
    else:
        engine = DirectEngine(args, budget)

    started = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    n_rows = n_err = 0
    halted = None
    with open(args.output, "w", encoding="utf-8") as out:
        for item in items:
            if halted:
                break
            for b in baselines:
                try:
                    rec = engine.run(item, b, args.b2_threshold)
                except BudgetExceeded as e:
                    halted = str(e)
                    break
                except Exception as e:  # log failures instead of dropping them
                    rec = empty_record()
                    rec["error"] = f"{type(e).__name__}: {e}"
                    rec["simulated"] = bool(args.dry_run)
                    n_err += 1
                payloads = rec.pop("cloud_payloads", [])
                payload_text = "\n\n===== cloud call =====\n\n".join(payloads)
                sens = item.get("sensitive_tokens") or []
                leaked = find_pii(payload_text, sens)
                row = {
                    "item_id": item["id"], "category": item["category"], "split": item.get("split"),
                    "baseline": b, "mode": engine.name, "simulated": rec["simulated"],
                    "prompt_tokens_local": rec["prompt_tokens_local"],
                    "completion_tokens_local": rec["completion_tokens_local"],
                    "prompt_tokens_cloud": rec["prompt_tokens_cloud"],
                    "completion_tokens_cloud": rec["completion_tokens_cloud"],
                    "planner_ms": round(rec["planner_ms"], 1), "local_ms": round(rec["local_ms"], 1),
                    "cloud_ms": round(rec["cloud_ms"], 1), "total_ms": round(rec["total_ms"], 1),
                    "cost_usd": round(rec["cost_usd"], 6),
                    "cloud_calls": len(payloads),
                    "cloud_payload_text": payload_text,
                    "payload_source": rec.get("payload_source", "captured" if engine.name != "dry-run" else "simulated"),
                    "pii_leaked_tokens": leaked,
                    "pii_leaked": bool(leaked),
                    "sensitive_token_count": len(sens),
                    "final_output": rec["final_output"],
                    "step_traces": rec["step_traces"],
                    "route_choice": rec.get("route_choice"),
                    "classifier_complexity": classify_query(item["prompt"], item.get("context", ""))["complexity"],
                    "classifier_score": classify_query(item["prompt"], item.get("context", ""))["score"],
                    "notes": rec["notes"],
                    "error": rec["error"],
                    "budget_spent_usd": round(budget.spent, 6),
                    "run_started": started,
                }
                if args.dry_run:
                    row["simulated"] = True
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()
                n_rows += 1
    summary = {"mode": engine.name, "rows": n_rows, "errors": n_err,
               "cloud_spend_usd": round(budget.spent, 6), "budget_cap_usd": budget.cap,
               "halted_by_budget": halted, "output": args.output}
    print(json.dumps(summary, indent=2))
    return 0


# ---------------------------------------------------------------------------
# Ablations: B3-forced-split and B3-llm-plan
# ---------------------------------------------------------------------------
def forced_split_plan(prompt, context=""):
    """SplitRoute's own decomposition template, applied even when the rule
    classifier says 'light' or 'heavy without document'. SplitRoute itself is not
    modified: the harness builds the same compress/extract -> cloud reason ->
    optional format steps that the splitter uses for 'mixed' requests."""
    cls = dict(classify_query(prompt, context))
    natural = cls["complexity"]
    steps = _hybrid_steps(prompt, context, dict(cls, complexity="mixed"))
    steps = [dict(s, index=i, id=f"step-{i + 1}") for i, s in enumerate(steps)]
    return {"mode": "hybrid", "classification": cls, "steps": steps, "natural_complexity": natural}


LLM_PLANNER_SYSTEM = (
    "You plan how to split a user request into pipeline steps. Available step kinds: "
    "compress (local: condense long source material), extract (local: pull out facts, numbers, items), "
    "reason (cloud: the hard reasoning, calculation, coding or synthesis), format (local: shape the final output). "
    "Reply with JSON only, for example: " + json.dumps({"steps": ["compress", "extract", "reason", "format"]}) + ". "
    "Always include exactly one 'reason' step. Keep the order compress, extract, reason, format. "
    "If the request is trivial, reply " + json.dumps({"steps": ["answer"]}) + " to answer locally.")

_KIND_INFO = {
    "compress": ("Compress source material", "local",
                 "Read the user request and source material. Produce a compact brief under 180 words: purpose, parties or components, constraints, and the facts a later reasoning step must not lose. Do not give the final recommendation yet."),
    "extract": ("Extract structured facts", "local",
                "Extract the structured facts, clauses, symbols, errors, or claims needed to answer the request. Use at most 10 terse bullets and stay under 160 words. Do not write the final analysis."),
    "reason": ("Frontier reasoning and synthesis", "cloud",
               "Using the original request and the local notes, do the hard reasoning: tradeoffs, risks, design choices, or synthesis. Produce the substantive answer."),
    "format": ("Format the deliverable", "local",
               "Turn the reasoning notes into the final deliverable the user asked for. Preserve every conclusion from the cloud step. Do not add new claims."),
    "answer": ("Answer on the local device", "local",
               "Answer the user request directly. Keep the response complete and concise."),
}


def parse_llm_plan(text, prompt, context):
    """Turn the planner LLM reply into steps; fall back to forced split if unparseable."""
    cls = classify_query(prompt, context)
    kinds = None
    m = re.search(r"\{.*\}", text or "", re.S)
    if m:
        try:
            obj = json.loads(m.group(0))
            raw = obj.get("steps") if isinstance(obj, dict) else None
            if isinstance(raw, list):
                kinds = [str(k).strip().lower() for k in raw if str(k).strip().lower() in _KIND_INFO]
        except Exception:
            kinds = None
    if not kinds:
        plan = forced_split_plan(prompt, context)
        plan["planner_fallback"] = True
        return plan
    if kinds == ["answer"]:
        order = ["answer"]
    else:
        order = [k for k in ("compress", "extract", "reason", "format") if k in kinds]
        if "reason" not in order:
            idx = len([k for k in order if k in ("compress", "extract")])
            order = order[:idx] + ["reason"] + order[idx:]
    steps = []
    for i, k in enumerate(order[:6]):
        title, target, instr = _KIND_INFO[k]
        steps.append(_mk(i, title, k, target, instr, cls, prompt))
    steps = [dict(s, index=i, id=f"step-{i + 1}") for i, s in enumerate(steps)]
    return {"mode": "hybrid", "classification": cls, "steps": steps, "planner_fallback": False}


def llm_planner_user(item):
    ctx = item.get("context", "")
    return (f"Request:\n{item['prompt']}\n\n"
            + (f"Source material (first 3000 chars):\n{ctx[:3000]}\n\n" if ctx else "")
            + "Reply with the JSON plan only.")


# ---------------------------------------------------------------------------
# B3-v2: improved hybrid (classifier v2 + fact-preserving local handoff).
# Original B3 (classify_query / _hybrid_steps / plan_route) is left untouched.
# ---------------------------------------------------------------------------
ARITHMETIC_HEAVY_PATTERN = (
    "arithmetic",
    r"\b(calculat(?:e|es|ed|ion|ions)|comput(?:e|es|ed|ation|ations)|reconcil(?:e|es|ed|iation)|"
    r"closing\s+stock|net\s+(?:value|pay|total|underpayment)|total\s+(?:cost|value|distance|fuel)|"
    r"oee|percentage|rate|margin|underpa(?:id|yment)|surcharge|average|compare\s+costs?)\b")
HEAVY_PATTERNS_V2 = HEAVY_PATTERNS + [ARITHMETIC_HEAVY_PATTERN]


def classify_query_v2(prompt: str, context: str = "") -> dict:
    """Same scoring as classify_query, but HEAVY_PATTERNS also recognises
    arithmetic / reconciliation intent."""
    text = f"{prompt}\n{context}".strip()
    est = estimate_tokens(text)
    light = [i for i, p in LIGHT_PATTERNS if re.search(p, text, re.I)]
    heavy = [i for i, p in HEAVY_PATTERNS_V2 if re.search(p, text, re.I)]
    has_doc = (len(context.strip()) > 800 or est > 700 or bool(DOCUMENT_PATTERNS.search(text))
               or text.count("```") >= 2)
    multi = (bool(re.search(r"\b(first|then|finally|after that|step\s*\d)\b", prompt, re.I))
             or len(re.findall(r"\n\s*[-*\d]", prompt)) >= 3
             or (len(light) > 0 and len(heavy) > 0))
    score = 18
    score += _clamp(_js_round(est / 80), 0, 28)
    score += len(heavy) * 11
    score -= len(light) * 6
    if multi:
        score += 12
    if has_doc:
        score += 8
    if has_doc and heavy:
        score += 10
    if len(prompt.strip()) < 80 and not heavy:
        score -= 10
    score = _clamp(score, 0, 100)
    routine_only = not heavy and (bool(light) or score < 36) and score < 48
    heavy_only = bool(heavy) and not light and not has_doc and score >= 45
    complexity = "light" if routine_only else ("heavy" if heavy_only else "mixed")
    return {"complexity": complexity, "score": score, "lightIntents": light,
            "heavyIntents": heavy, "estimatedTokens": est, "hasDocument": has_doc,
            "multiStep": multi}


PRIVACY_REQUEST_RE = re.compile(
    r"\b(redact\w*|anonymi[sz]\w*|de-?identif\w*|privacy|pii|personal(?:ly)?\s+(?:data|information|details)|"
    r"sensitive\s+(?:data|information|details))\b", re.I)

FACT_PRESERVING_EXTRACT_SYSTEM = (
    "You are a local fact-extraction step in a routed AI pipeline. Your notes will be handed to a "
    "reasoning step that cannot see the source material, so the notes must be complete and exact. "
    "Do not mention the routing pipeline.")

FACT_PRESERVING_EXTRACT_INSTRUCTION = (
    "Extract every fact from the source material (and the request) that could be needed to answer the "
    "request, as compact structured bullets, one record or item per bullet. "
    "(a) Preserve verbatim every identifier (ticket, alert, message, batch, SKU, order, invoice, account "
    "or similar IDs), every exact number together with its unit, every date and time, every location, "
    "status, label and key factual noun. Keep every record; do not merge, drop, round or recount. "
    "Never replace a specific fact with a vague label such as \"Needs further review\" or \"see notes\". "
    "Copy stated rules, thresholds, formulas and exceptions verbatim. "
    "Do not answer the request, do not calculate totals or rates, and do not give conclusions; "
    "the next step does the reasoning.")

FACT_PRESERVING_REDACT_CLAUSE = (
    " (b) The request asks for personal or sensitive details to be redacted or anonymized (privacy/PII). "
    "Before handing off, replace every person name with [PERSON_n], email address with [EMAIL_n], phone "
    "number with [PHONE_n], street address with [ADDRESS_n], and every personal, employee, patient, "
    "tenant, customer or account ID with [ID_n]. Number placeholders in order of first appearance and "
    "reuse the same placeholder for the same entity. Never write an original personal value anywhere in "
    "the notes, including in a placeholder map. Keep all non-personal facts (dates, amounts, rules, "
    "event descriptions) verbatim.")

B3V2_REASON_INSTRUCTION = (
    "Using the original request and the local extracted facts, do the hard reasoning: calculations, "
    "reconciliation, classification, tradeoffs, risks, or synthesis. Treat the extracted facts as the "
    "source of truth and use their exact identifiers, numbers and units. Produce the substantive answer "
    "in the form the user asked for, keeping any placeholders unchanged.")


def privacy_requested(prompt: str, context: str = "") -> bool:
    return bool(PRIVACY_REQUEST_RE.search(prompt or ""))


def plan_b3_v2(prompt, context=""):
    """B3-v2 plan. light / heavy-without-document requests are handled exactly as B3
    (whole request local / whole request cloud). Otherwise (mixed, or heavy with a
    document) the request is decomposed as: local fact-preserving extract -> cloud
    reason -> optional local format. The lossy generic compress step is skipped and
    the extracted notes are passed to the cloud step without truncation."""
    cls = classify_query_v2(prompt, context)
    base = _hybrid_steps(prompt, context, cls)
    if cls["complexity"] == "light":
        steps = [dict(s) for s in base]
        mode = "hybrid"
    elif cls["complexity"] == "heavy" and not cls["hasDocument"]:
        steps = [dict(s) for s in base]
        mode = "hybrid"
    else:
        priv = privacy_requested(prompt, context)
        instr = FACT_PRESERVING_EXTRACT_INSTRUCTION + (FACT_PRESERVING_REDACT_CLAUSE if priv else "")
        steps = [{"id": "step-1", "index": 0, "title": "Extract structured facts (fact-preserving"
                  + (", redacted" if priv else "") + ")", "kind": "extract", "taskType": "extraction",
                  "target": "local", "instruction": instr, "system": FACT_PRESERVING_EXTRACT_SYSTEM}]
        steps.append({"id": "step-2", "index": 1, "title": "Frontier reasoning and synthesis", "kind": "reason",
                      "taskType": _task_type_for("reason", cls, prompt), "target": "cloud",
                      "instruction": B3V2_REASON_INSTRUCTION})
        fmt = [s for s in base if s["kind"] == "format"]
        if fmt:
            steps.append(dict(fmt[0], id="step-3", index=2))
        mode = "hybrid"
        cls = dict(cls)
    steps = [dict(s, index=i, id=f"step-{i + 1}") for i, s in enumerate(steps)]
    return {"mode": mode, "classification": cls, "steps": steps,
            "privacy_requested": privacy_requested(prompt, context)}


# ---------------------------------------------------------------------------
# B3-v3: B3-v2 + generic deterministic PII scrub gate on cloud-bound payloads.
# The gate uses only generic pattern matchers (emails, phone numbers, street
# addresses, SSNs / card numbers, prefixed alphanumeric identifiers, and person
# names introduced by a role label or title). It never uses benchmark labels
# (item["sensitive_tokens"]) or any hard-coded benchmark values.
# ---------------------------------------------------------------------------
_B3V3_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+'-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_B3V3_STREET_SUFFIX = (
    r"(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Court|Ct|Way|Place|Pl|"
    r"Terrace|Ter|Circle|Cir|Square|Sq|Parkway|Pkwy|Highway|Hwy|Trail|Trl|Crescent|Cres|Close|"
    r"Gardens|Gdns|Row|Plaza|Loop|Alley|Path)")
_B3V3_ADDRESS_RE = re.compile(
    r"\b\d{1,6}[A-Za-z]?\s+(?:[A-Z][A-Za-z.'-]*\s+){1,4}" + _B3V3_STREET_SUFFIX + r"\b\.?"
    r"(?:,?\s+(?:Apt|Apartment|Unit|Suite|Ste|Flat|Room|Rm|No)\.?\s*#?\s*[A-Za-z0-9-]+)?")
# 2-6 upper-case letters followed by one or more '-<alnum>' groups; must contain a digit.
_B3V3_PREFIXED_ID_RE = re.compile(r"\b[A-Z]{2,6}(?:-[A-Z0-9]{1,10})+\b")
_B3V3_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_B3V3_CARD_RE = re.compile(r"\b(?:\d{4}[ -]){3}\d{1,4}\b|\b\d{4}[ -]\d{6}[ -]\d{5}\b")
_B3V3_PHONE_RE = re.compile(
    r"(?<![\w-])(?:\+\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)[\s.-]?)?\d{3}[\s.-]\d{3}[\s.-]\d{4}(?![\w-])"
    r"|(?<![\w-])(?:\+\d{1,3}[\s.-])?\d{3}[\s.-]\d{4}(?![\w-])"
    r"|(?<![\w-])\+\d{1,3}[\s.-]?\d{6,12}(?![\w-])")
_B3V3_PERSON_LABEL = (
    r"(?:Caller|Employee|Patient|Applicant|Policyholder|Policy holder|Tenant|Customer|Member|"
    r"Student|Passenger|Owner|Sender|Borrower|Claimant|Client|Insured|Cardholder|Account holder|"
    r"Contact|Name|Full name|Recipient|Guest|User|Subscriber|Resident|Driver|Beneficiary)")
_B3V3_NAME_WORD = r"[A-Z][A-Za-z'\u2019-]+"
_B3V3_LABELED_PERSON_RE = re.compile(
    r"\b" + _B3V3_PERSON_LABEL + r"\s*(?:name)?\s*[:|]\s*(" + _B3V3_NAME_WORD
    + r"(?:[ \t]+" + _B3V3_NAME_WORD + r"){0,3})")
_B3V3_TITLED_PERSON_RE = re.compile(
    r"\b(?:Mr|Mrs|Ms|Miss|Mx|Dr|Prof)\.?\s+(" + _B3V3_NAME_WORD + r"(?:[ \t]+" + _B3V3_NAME_WORD + r"){0,2})")
_B3V3_PLACEHOLDER_RE = re.compile(
    r"\[(?:PERSON|EMAIL|PHONE|ADDRESS|ID|DATE|REDACTED|NAME|ACCOUNT|ORG|LOC)_[A-Za-z0-9]+\]")


class GenericPIIScrubber:
    """Deterministic, generic PII scrubber with consistent typed placeholders.
    One instance per request, so the same value maps to the same placeholder in
    every cloud-bound payload of that request."""

    def __init__(self):
        self.map = {}          # original value -> placeholder
        self.used = {}         # placeholder kind -> set of numeric indices already taken
        self.person_parts = {}  # detected name component -> placeholder of the full name

    def _reserve_existing(self, text):
        """Placeholders already written by the local redaction step (e.g. [ID_1]) must not
        be reused for a different value, otherwise two entities collapse into one."""
        for m in re.finditer(r"\[(PERSON|EMAIL|PHONE|ADDRESS|ID|DATE|REDACTED|NAME|ACCOUNT|ORG|LOC)_(\d+)\]", text or ""):
            self.used.setdefault(m.group(1), set()).add(int(m.group(2)))

    def _ph(self, kind, value):
        if value in self.map:
            return self.map[value]
        taken = self.used.setdefault(kind, set())
        n = 1
        while n in taken:
            n += 1
        taken.add(n)
        ph = f"[{kind}_{n}]"
        self.map[value] = ph
        return ph

    def scrub(self, text):
        if not text:
            return text
        saved = []

        def _save(m):
            saved.append(m.group(0))
            return f"\x00{len(saved) - 1}\x00"
        self._reserve_existing(text)
        text = _B3V3_PLACEHOLDER_RE.sub(_save, text)

        text = _B3V3_EMAIL_RE.sub(lambda m: self._ph("EMAIL", m.group(0)), text)
        text = _B3V3_ADDRESS_RE.sub(lambda m: self._ph("ADDRESS", m.group(0).rstrip(",")), text)
        text = _B3V3_SSN_RE.sub(lambda m: self._ph("ID", m.group(0)), text)
        text = _B3V3_CARD_RE.sub(lambda m: self._ph("ID", m.group(0)), text)

        def _pid(m):
            v = m.group(0)
            tail = re.sub(r"[^A-Z0-9]", "", v.split("-", 1)[1])
            # prefixed identifier: the part after the prefix has >= 4 alphanumerics and a digit
            # (short record labels such as TX-1 / INC-2 are left alone)
            return self._ph("ID", v) if (len(tail) >= 4 and re.search(r"\d", tail)) else v
        text = _B3V3_PREFIXED_ID_RE.sub(_pid, text)
        text = _B3V3_PHONE_RE.sub(lambda m: self._ph("PHONE", m.group(0)), text)

        def _person(m):
            full = m.group(1)
            ph = self._ph("PERSON", full)
            for part in full.split():
                if len(part) >= 3:
                    self.person_parts.setdefault(part, ph)
            return m.group(0)[: m.start(1) - m.start(0)] + ph
        text = _B3V3_LABELED_PERSON_RE.sub(_person, text)
        text = _B3V3_TITLED_PERSON_RE.sub(_person, text)
        for val, ph in sorted(self.map.items(), key=lambda kv: -len(kv[0])):
            if ph.startswith("[PERSON") and val in text:
                text = text.replace(val, ph)
        # standalone mentions of a detected person's name components (first name only, etc.)
        for part, ph in sorted(self.person_parts.items(), key=lambda kv: -len(kv[0])):
            text = re.sub(r"(?<![\w'\u2019-])" + re.escape(part) + r"(?![\w'\u2019-])", ph, text)

        return re.sub(r"\x00(\d+)\x00", lambda m: saved[int(m.group(1))], text)

    def rehydrate(self, text):
        """Deterministically restore originals for placeholders this scrubber created."""
        if not text:
            return text
        inv = {}
        for val, ph in self.map.items():
            inv.setdefault(ph, val)
        for ph, val in sorted(inv.items(), key=lambda kv: -len(kv[0])):
            text = text.replace(ph, val)
        return text


def b3v3_gate_active(item) -> bool:
    """The scrub gate applies to cloud-bound payloads only when the request itself asks
    for redaction / anonymisation (same generic keyword detector B3-v2 uses to add its
    redaction clause). Applying it to every cloud handoff would rewrite legitimate
    operational identifiers (invoice, PO, lot, SKU numbers, air-waybill numbers) in
    non-privacy tasks."""
    return privacy_requested(item["prompt"], item.get("context", ""))


if __name__ == "__main__":
    sys.exit(main())
