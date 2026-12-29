#!/usr/bin/env python3
"""Extract every prompt / system prompt used by the experiment harnesses into prompts/.
Reads code only; makes no model calls."""
import ast, json, os, sys, collections
ART = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ART, "code"))

def consts(path):
    tree = ast.parse(open(path, encoding="utf-8").read())
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                v = ast.literal_eval(node.value)
            except Exception:
                continue
            if isinstance(v, str) and len(v) > 25 and not node.targets[0].id.startswith("_OR_") and "PATTERN" not in node.targets[0].id and not node.targets[0].id.endswith("_RE"):
                out[node.targets[0].id] = v
    return out

lines = ["# Prompts and system prompts used in the SplitRoute experiments", "",
         "Extracted verbatim from `code/run_experiment.py` and `code/run_phase4.py` by `prompts/extract_prompts.py`.", ""]
for f in ("run_experiment.py", "run_phase4.py"):
    c = consts(os.path.join(ART, "code", f))
    lines.append(f"## String constants in `code/{f}` ({len(c)})")
    lines.append("")
    for k, v in c.items():
        lines += [f"### `{k}`", "", "```text", v, "```", ""]

import run_experiment as rexp
bench = [json.loads(l) for l in open(os.path.join(ART, "benchmark/benchmark_120.jsonl")) if l.strip()]
steps_seen = collections.OrderedDict()
sys_seen = collections.OrderedDict()
for it in bench:
    p, c = it["prompt"], it.get("context", "") or ""
    plans = {"B3 (classifier plan)": rexp.plan_route(p, c, "hybrid")}
    try:
        plans["B3-v2/B3-v3 plan"] = rexp.plan_b3_v2(p, c)
    except Exception as e:
        pass
    for name, plan in plans.items():
        for s in plan.get("steps", []):
            key = (name, s.get("title"), s.get("kind"), s.get("target"), s.get("instruction"))
            steps_seen.setdefault(key, 0)
            steps_seen[key] += 1
            sys_seen.setdefault(s.get("system") or rexp.system_for(s), 0)
            sys_seen[s.get("system") or rexp.system_for(s)] += 1
lines += ["## Step instructions produced by the planners over the 120 benchmark items", "",
          "Each distinct (plan, step title, kind, target, instruction) is listed once, with the number of benchmark items whose plan contains it.", ""]
for (name, title, kind, target, instr), n in steps_seen.items():
    lines += [f"### {name}: {title} (kind `{kind}`, target `{target}`, {n} items)", "", "```text", instr or "", "```", ""]
fp = "Answer the user request in full, using all provided context."
lines += ["### B_fp_v4 cloud step (kind `full`, target `cloud`): Full query on the cloud frontier model", "",
          "Used for every cloud-routed item under matched full-prompt redaction (`code/run_phase4.py`). The plan mode is `cloud`, so the raw source material is attached.", "",
          "```text", fp, "```", ""]
lines += ["## System messages used for steps", ""]
for s, n in sys_seen.items():
    lines += [f"({n} step instances)", "", "```text", s, "```", ""]
lines += ["## Serialized cloud user message format", "",
          "From `user_for()` in `code/run_experiment.py`: the user message is the concatenation, separated by blank lines, of:", "",
          "1. `Step kind: <kind>`", "2. `Original request:` followed by the original prompt, verbatim", "3. `Source material:` followed by the raw context, only if context exists and (mode is cloud, or the step kind is `full`, or there are no prior step outputs)",
          "4. `Prior step outputs:` followed by the earlier step outputs (local notes), untruncated for B3-v2 onward", "5. `Step instruction:` followed by the step instruction", ""]
open(os.path.join(ART, "prompts/prompts.md"), "w", encoding="utf-8").write("\n".join(lines))
print("wrote prompts/prompts.md", len(steps_seen), "distinct step instructions")
