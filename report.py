"""One line per saved run, then the range and median for each version. Usage: .venv/bin/python report.py results/*.json"""
import json, pathlib, statistics, sys
from agent import missing, numbers

KEY = json.load(open("answers.json"))
SAMPLE = pathlib.Path("sample")

def score(verdicts):
    """Planted mistakes caught, and claims called wrong that hold no planted mistake."""
    wrong = [v["claim"] for v in verdicts if v["status"] == "wrong"]
    caught = [k["phrase"] for k in KEY if any(k["phrase"] in c for c in wrong)]
    return caught, [c for c in wrong if not any(k["phrase"] in c for k in KEY)]

def swept(verdicts):
    """Distinct numbers inside claims called wrong, apart from the planted ones: true numbers that got the label too."""
    planted = {k["wrong"] for k in KEY}
    return {n for v in verdicts if v["status"] == "wrong" for n in numbers(v["claim"])} - planted

def row(path):
    r = json.load(open(path))
    chats = [s for s in r["spans"] if s["op"] == "chat"]
    total = lambda key: sum(s["attrs"].get(f"gen_ai.usage.{key}", 0) for s in chats)
    caught, false = score(r["verdicts"])
    # Runs from before the version was saved are named after the git tag they came from.
    version = r.get("version") or {"before": "v1", "after": "v2"}[pathlib.Path(path).stem.split("-")[0]]
    return {"run": pathlib.Path(path).stem, "version": version, "finished": r["finished"], "seconds": round(next(s["seconds"] for s in r["spans"] if s["op"] == "invoke_agent")),
            "agy calls": len(chats), "input": total("input_tokens"), "of it cached": total("cache_read.input_tokens"), "output": total("output_tokens"),
            "failed tools": sum("error.type" in s["attrs"] for s in r["spans"] if s["op"] == "execute_tool"), "verdicts": len(r["verdicts"]),
            "unchecked numbers": len(missing(SAMPLE, r["verdicts"])), "caught": len(caught), "false alarms": len(false), "true numbers inside a wrong claim": len(swept(r["verdicts"])),
            "91% filed as": next((v["status"] for v in r["verdicts"] if "91%" in v["claim"]), "skipped")}, false

if __name__ == "__main__":
    rows, alarms = [], []
    for path in sys.argv[1:]:
        one, false = row(path)
        rows.append(one)
        alarms += [f"{one['run']}: {c}" for c in false]
    show = lambda v: f"{v:,}" if isinstance(v, int) and not isinstance(v, bool) else str(v)
    print("| " + " | ".join(rows[0]) + " |\n|" + "---|" * len(rows[0]))
    for r in rows:
        print("| " + " | ".join(show(v) for v in r.values()) + " |")
    print()
    for version in sorted({r["version"] for r in rows}):
        mine = [r for r in rows if r["version"] == version]
        print(f"{version}, {len(mine)} runs: " + "; ".join(f"{k} {show(min(x))} to {show(max(x))}, median {show(round(statistics.median(x)))}"
              for k in rows[0] if isinstance(rows[0][k], int) and k != "finished" for x in [[r[k] for r in mine]]))
    print("Called wrong without a planted mistake:", alarms or "none")
