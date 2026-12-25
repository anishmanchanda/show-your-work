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

| Clean runs, 25 Dec | v1 (2 runs) | v2 (2 runs) | v3 (2 runs) |
|---|---|---|---|
| Time | 109 and 125 s | 130 and 114 s | 142 and 134 s |
| `agy` calls | 7 and 8 | 8 and 7 | 9 and 9 |
| Input tokens | 140,972 and 162,600 | 187,571 and 188,980 | 192,907 and 193,402 |
| Cached part of the input | 71,340 and 107,010 | 109,827 and 125,762 | 138,543 and 123,739 |
| Output tokens | 3,155 and 3,674 | 4,158 and 3,907 | 4,056 and 3,859 |
| Numbers with no verdict | 5 and 5 | 0 and 0 | 0 and 0 |
| Planted mistakes caught, out of 4 | 4 and 4 | 4 and 4 | 4 and 4 |
| True claims called wrong | 0 and 0 | 0 and 0 | 0 and 0 |
| True numbers inside a claim called wrong | 12 and 12 | 2 and 1 | 1 and 1 |
| "91% of colleges" filed as | skipped, both times | not a result, both times | no evidence, both times |

Two clean runs per version is a small sample. I also have four earlier runs, two of v1 and two of v2, but some of them ran at the same time, so I don't use their timings.

### 1. How the agent performs

**Nearly all of the input isn't mine.** I sent `agy` one tiny prompt, "Reply with the word ok." It used 18,195 input tokens, three times out of three. My sentence is only a few of them. The rest is what `agy` adds by itself: its own instructions, and probably its own tools, which I can't see. It adds them to every call, so it was about 85% to 90% of all the input tokens in these six runs.

**Time follows the number of calls.** Most calls took 13 to 17 seconds, whatever they did. My own tools took almost no time. The only way to make this agent faster is to make fewer calls.

I can't give a cost. `agy` doesn't report one, and I have no price for the model name it uses.

### 2. What went wrong

**The first version stopped early and looked fine.** It caught all four planted mistakes and said it was done. But it left five numbers with no verdict, and one of them was "91% of colleges", the biggest claim in the README. It also put whole paragraphs under one "wrong" verdict, so true numbers got the same label as the false one. In both clean runs, 12 true numbers sat inside a claim called wrong.

**Then I fooled myself about tokens.** My second version records verdicts in batches. Going by `agy`'s `input_tokens`, my first two runs of version one used 252,925 and 125,117, and the first two of version two used 61,033 and 78,144. It looked like a big saving. It wasn't. `agy` leaves cached tokens out of `input_tokens`, and Sentry's docs say the input total should include them. In the cached calls, the cached number was several times bigger than the "input" number, so it couldn't be a part of it. My second version just had more of its input cached. With the cached tokens added back, the same four runs used 270,205 and 159,677, then 168,553 and 164,635. The saving was gone.

**The second version hid a claim.** It couldn't finish until every number had a verdict. So it filed "91% of colleges leave out or understate what students will really pay" as `not_a_result`. That is a factual claim, and no saved file backs it up. The right answer is `no_evidence`.

**Some calls were really two.** Four `chat` spans, all in version two, had 41,000 to 44,500 input tokens, about twice as many as the calls next to them. Where I saved `agy`'s own reply, it still said it took one turn. I think `agy` asked the model twice inside one call, but I can't see inside it to be sure.

[[SCREENSHOT: v1 AI Spans]]

### 3. How I fixed it

**Stopping early:** `done` now checks the README itself and refuses while any number has no verdict. The refusal shows up in the trace as a failed tool call with the missing numbers in the message, for example "no verdict yet for: 23; 104708". The agent reads that, fills the gaps and tries again. Verdicts of supported or wrong also need a quote that really is in the file.

**The hidden claim:** I wanted to know if the prompt or the tool description caused it. I took the exact moment from a saved trace and replayed it, changing one text at a time, twice each:

| What I changed | First replay | Second replay |
|---|---|---|
| Nothing | `not_a_result` | left the claim out |
| Tool description | `no_evidence` | left the claim out |
| Prompt | `no_evidence` | opened more files first |

Changing either text fixed the label. I changed the prompt, because it had caused the skipping too: it asked about each number the README "claims as a result", and a government statistic isn't the project's own result. Now it asks about each number. Six replays are a small test, so I checked it with full runs. Both full runs of version three filed the 91% claim as `no_evidence`. All four runs of version two had filed it as `not_a_result`. Version three also opened the data file by itself and found the proof for two grade limits that version two had waved through as "not a result".

**The tokens:** I add the cached tokens back before sending the span, and I also save what `agy` said, so anyone can check the sum.

**What didn't get better:** All three versions caught all four planted mistakes, so my changes didn't improve that. Version three is also the slowest and uses the most tokens: 134 and 142 seconds, against 109 and 125 for version one. It does more checking, and that costs calls. The first version looked cheap because it skipped work. The quote check is weak too: in one run, version three backed up "nine real colleges" with a quote that only shows where the list starts.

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
