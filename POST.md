---
title: My agent checked every number in a README. Its traces caught me misreading one of my own
published: false
tags: devchallenge, sentrychallenge
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02)*

## What I Built

A README says "534 of 1,000 cases". Someone reruns the tests, the number changes, and the README doesn't. Nobody notices.

**Show Your Work** reads a project's README, takes each number in it, and looks for the saved file that backs it up. It files each claim as supported, wrong, no evidence, or not a result, and it has to quote the file. It's for people who publish results and want to find a wrong number before a reader does.

It's a small Python loop with five tools: list files, read a file, search, record verdicts, and done. The model is Gemini (`gemini-4-hydrogen-low`), called through the `agy` command line.

To test it, I used the README of The Catch, a project of mine about college scholarships. Four numbers in the copy were changed on purpose, and the answers are kept outside the folder the agent can read.

## Demo

[[DEMO]]

## Code

[[CODE LINK]]

## How I Traced My Agent with Sentry

I used the Sentry Python SDK 3.1.0. `agy` is a command line program, so there's no ready-made integration for it, and I made the spans by hand:

- **`invoke_agent`** covers the whole run.
- **`chat`** covers one `agy` call. It has the messages, the tool list, and the input, cached, output and reasoning tokens.
- **`execute_tool`** covers one tool. It has the arguments and the result. If the tool fails, it has an error status and the message.

Each span has the same `gen_ai.conversation.id`, so a run shows up as one conversation. Each span also has the agent's version, so I can compare the three versions.

One thing to know if you wrap a command line program: Sentry's Python SDK also traces subprocesses. For us that would have added a span named after the whole command, prompt included. I turned that integration off.

[[SCREENSHOT: AI Agents overview]]

## What the Traces Showed

I ran three versions of the agent. The numbers below come from the span records the agent saves on my machine, from runs on 25 December. [[UPDATE: replace with the live runs shown in the screenshots]]

@@TABLE@@

### 1. How the agent performs

**Nearly all of the input isn't mine.** I sent `agy` one tiny prompt, "Reply with the word ok." It used 18,195 input tokens, three times out of three. My sentence is only a few of them. The rest is what `agy` adds by itself: its own instructions, and probably its own tools, which I can't see. It adds them to every call, so @@OVERHEAD@@.

**Time follows the number of calls.** Most calls took 13 to 17 seconds, whatever they did. My own tools took almost no time. The only way to make this agent faster is to make fewer calls.

I can't give a cost. `agy` doesn't report one, and I have no price for the model name it uses.

### 2. What went wrong

**The first version stopped early and looked fine.** It caught all four planted mistakes and said it was done. But it left @@V1MISSED@@ numbers with no verdict, and one of them was "91% of colleges", the biggest claim in the README. It also put whole paragraphs under one "wrong" verdict, so true numbers got the same label as the false one. @@SWEPT@@

**Then I fooled myself about tokens.** My second version records verdicts in batches. Going by `agy`'s `input_tokens`, my first two runs of version one used 252,925 and 125,117, and the first two of version two used 61,033 and 78,144. It looked like a big saving. It wasn't. `agy` leaves cached tokens out of `input_tokens`, and Sentry's docs say the input total should include them. In the cached calls, the cached number was several times bigger than the "input" number, so it couldn't be a part of it. My second version just had more of its input cached. With the cached tokens added back, the same four runs used 270,205 and 159,677, then 168,553 and 164,635. The saving was gone.

**The second version hid a claim.** It couldn't finish until every number had a verdict. So it filed "91% of colleges leave out or understate what students will really pay" as `not_a_result`. That is a factual claim, and no saved file backs it up. The right answer is `no_evidence`.

**Some calls were really two.** A few `chat` spans had about 44,000 input tokens, twice as many as the calls next to them. `agy` still said it took one turn. In one of them, the cached part was exactly the size of the whole prompt. I think `agy` asked the model twice inside one call, but I can't see inside it to be sure.

[[SCREENSHOT: v1 AI Spans]]

### 3. How I fixed it

**Stopping early:** `done` now checks the README itself and refuses while any number has no verdict. The refusal shows up in the trace as a failed tool call with the missing numbers in the message, for example "no verdict yet for: 23; 104708". The agent reads that, fills the gaps and tries again. Verdicts of supported or wrong also need a quote that really is in the file.

**The hidden claim:** I wanted to know if the prompt or the tool description caused it. I took the exact moment from a saved trace and replayed it, changing one text at a time, twice each:

| What I changed | First replay | Second replay |
|---|---|---|
| Nothing | `not_a_result` | left the claim out |
| Tool description | `no_evidence` | left the claim out |
| Prompt | `no_evidence` | opened more files first |

Changing either text fixed the label. I changed the prompt, because it had caused the skipping too: it asked about each number the README "claims as a result", and a government statistic isn't the project's own result. Now it asks about each number. Six replays are a small test, so I checked it with full runs. @@V3@@

**The tokens:** I add the cached tokens back before sending the span, and I also save what `agy` said, so anyone can check the sum.

**What didn't get better:** @@NOTBETTER@@

[[SCREENSHOT: v3 AI Spans]]

## Traces and Screenshots

[[SCREENSHOT: AI Agents models]]

[[SCREENSHOT: AI Agents tools]]

[[SCREENSHOT: chat tokens]]

## Bonus

**Broken tool calls:** the refused `done` calls are the useful ones. They're the agent being told it isn't finished.

[[SCREENSHOT: refused done]]

**Conversations:** each run is one conversation, with the README, the files and the verdicts in order.

[[SCREENSHOT: v3 conversation]]

**Wasted tokens:** the 18,195 tokens `agy` adds to every call. I can't remove them, but I can make fewer calls.

---

**How this was made:** Claude wrote most of the code and drafted this post. Gemini, through `agy`, is the model inside the agent. The four wrong numbers were planted on purpose, and the sample README is from my own project. I only tested this one README, so I don't know how well the agent does on others.
