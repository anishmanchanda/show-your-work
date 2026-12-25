"""The parts every version shares: one traced agy call, and one traced tool call."""
import json, subprocess, tempfile
import tracing

MODEL = "gemini-4-hydrogen-low"

def messages(history):
    """The same history the model gets as text, split into turns so Sentry can show it as a conversation."""
    def turn(line):
        for start, role in (("You: ", "assistant"), ("Result: ", "tool")):
            if line.startswith(start):
                return {"role": role, "parts": [{"type": "text", "content": line[len(start):]}]}
        return {"role": "user", "parts": [{"type": "text", "content": line}]}
    return json.dumps([turn(line) for line in history], ensure_ascii=False)

def ask(system, tools, history):
    """One call of the agy command line. Returns the model's text."""
    prompt = system + "\n\nSo far:\n" + "\n".join(history) + "\n\nNext JSON:"
    with tracing.span("chat", f"chat {MODEL}", **{"gen_ai.request.model": MODEL, "gen_ai.provider.name": "gcp.gemini",
                      "gen_ai.system_instructions": system, "gen_ai.tool.definitions": json.dumps(tools), "gen_ai.input.messages": messages(history)}) as put:
        with tempfile.TemporaryDirectory() as empty:
            run = subprocess.run(["agy", "--output-format", "json", "--sandbox", "--model", MODEL, "--disable-slash-commands", "-p", prompt],
                                 cwd=empty, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180)
        if "{" not in run.stdout:
            raise RuntimeError(f"agy gave no JSON, exit code {run.returncode}")
        reply = json.loads(run.stdout[run.stdout.index("{"):])
        if reply["status"] != "SUCCESS":
            raise RuntimeError(f"agy status {reply['status']}")
        use = reply["usage"]
        put("gen_ai.response.model", MODEL)  # agy doesn't name the exact model that answered
        put("gen_ai.usage.input_tokens", use["input_tokens"] + use["cache_read_tokens"])  # agy leaves cached tokens out; Sentry wants them in
        put("gen_ai.usage.output_tokens", use["output_tokens"])
        put("gen_ai.usage.cache_read.input_tokens", use["cache_read_tokens"])
        put("gen_ai.usage.reasoning.output_tokens", use["thinking_tokens"])
        put("agy.usage", json.dumps(use))  # as agy gave it, so the sum above can be checked
        put("agy.num_turns", reply.get("num_turns", 0))
        put("gen_ai.output.messages", json.dumps([{"role": "assistant", "parts": [{"type": "text", "content": reply["response"]}]}], ensure_ascii=False))
        return reply["response"]

def tool_span(tools, name, args):
    about = next((t["description"] for t in tools if t["name"] == name), "not one of our tools")
    return tracing.span("execute_tool", f"execute_tool {name}", **{"gen_ai.tool.name": name, "gen_ai.tool.description": about, "gen_ai.tool.call.arguments": json.dumps(args, ensure_ascii=False)})
