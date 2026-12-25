"""Run one version on the sample. Usage: .venv/bin/python run.py v1|v2|v3 label [folder]"""
import importlib, pathlib, sys
import agent, tracing

VERSIONS = {"v1": "versions.v1", "v2": "versions.v2", "v3": "agent"}

def main(version, label, folder="sample"):
    run = importlib.import_module(VERSIONS[version]).run
    dsn_set = tracing.start(version, label)
    root, verdicts, finished, error = pathlib.Path(folder).resolve(), [], False, None
    try:
        with tracing.span("invoke_agent", "invoke_agent Show Your Work", **{"gen_ai.input.messages": '[{"role": "user", "parts": [{"type": "text", "content": "Task: check README.md"}]}]'}) as put:
            try:
                finished = run(root, verdicts)
            finally:
                put("show_your_work.finished", finished)
                put("show_your_work.verdicts", len(verdicts))
                put("show_your_work.unchecked_numbers", len(agent.missing(root, verdicts)))
    except Exception as e:  # keep the bad runs too
        error = tracing.clean(f"{type(e).__name__}: {e}")[:300]
    tracing.save(f"results/{label}.json", {"version": version, "dsn_was_set": dsn_set, "finished": finished, "error": error, "verdicts": verdicts})
    print(label, "finished" if finished else f"stopped early ({error})", len(verdicts), "verdicts")
    return finished

if __name__ == "__main__":
    sys.exit(0 if main(*sys.argv[1:]) else 1)
