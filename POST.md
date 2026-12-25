---
title: My agent checked every number in a README. Its traces caught Claude misreading one of its own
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

{% youtube Z5iaqx9KJ2w %}

## Code

{% github anishmanchanda/show-your-work no-readme %}

## How I Traced My Agent with Sentry

We used the Sentry Python SDK 3.1.0. `agy` is a command line program, so there's no ready-made integration for it, and we made the spans by hand:

- **`invoke_agent`** covers the whole run.
- **`chat`** covers one `agy` call. It has the messages, the tool list, and the input, cached, output and reasoning tokens.
- **`execute_tool`** covers one tool. It has the arguments and the result. If the tool fails, it has an error status and the message.

Each span has the same `gen_ai.conversation.id`, so Sentry can group a run as one conversation. Each span also has the agent's version, so we can compare the three versions.

One thing to know if you wrap a command line program: Sentry's Python SDK also traces subprocesses. For us that would have added a span named after the whole command, prompt included. We turned that integration off.

![Sentry's Agents page with both live runs, one conversation each. The final version has one error](https://raw.githubusercontent.com/anishmanchanda/show-your-work/main/screenshots/conversations.png)

## What the Traces Showed

We ran three versions of the agent. All runs are from 25 December. Two of them, one of v1 and one of v3, went live to Sentry and are the ones in the screenshots. The rest were traced the same way but only saved on our machine.

| | v1 (5 runs) | v2 (4 runs) | v3 (3 runs) |
|---|---|---|---|
| Time, runs that went alone | 109, 110 and 125 s | 114 and 130 s | 134, 142 and 160 s |
| `agy` calls | 7 to 13 | 7 to 8 | 9 every time |
| Input tokens, cached ones included | 140,972 to 270,205 | 164,635 to 188,980 | 192,907 to 193,402 |
| Cached part of the input | 17,280 to 107,010 | 86,491 to 125,762 | 88,671 to 138,543 |
| Output tokens | 3,070 to 5,938 | 3,018 to 4,532 | 3,810 to 4,056 |
| Numbers with no verdict | 5 to 7 | 0 | 0 |
| Planted mistakes caught, out of 4 | 4 every time | 4 every time | 4 every time |
| True claims called wrong | 0 | 0 | 0 |
| True numbers inside a claim called wrong | 5 to 12 | 1 to 5 | 1 every time |
| "91% of colleges" filed as | skipped every time | not a result every time | no evidence every time |

This is a small sample. Some of the earlier runs of v1 and v2 went at the same time, so their timings are left out. The times come from runs that went one at a time.

### 1. How the agent performs

**Most of the input isn't ours.** We sent `agy` one tiny prompt, "Reply with the word ok." It used 18,195 input tokens, three times out of three. That sentence is only a few of them. The rest is what `agy` adds by itself: its own instructions, and probably its own tools, which we can't see. It adds them to every call. Counted once per call, that's 67% to 90% of all the input tokens in the eight runs we timed.

**Nearly all the time is waiting for the model.** Most calls took 13 to 18 seconds. The ones that wrote a big batch of verdicts took 22 to 26. One other call took 22, the first one in the live v3 run, and we don't know why. The agent's own tools took almost no time, so fewer calls is the best way to make this agent faster.

We can't give a cost. `agy` doesn't report one, and Sentry shows a dash for this model name.

### 2. What went wrong

**The first version stopped early and looked fine.** It caught all four planted mistakes and said it was done. But it left five to seven numbers with no verdict. One of them, every time, was "91% of colleges", the biggest claim in the README. In four of its five runs it also put whole paragraphs under one "wrong" verdict, so 12 true numbers got the same label as the false ones.

**Then Claude misread the tokens.** Claude wrote the code and ran the tests. The second version records verdicts in batches. Going by `agy`'s `input_tokens`, the first two runs of version one used 252,925 and 125,117, and the first two of version two used 61,033 and 78,144. It looked like a big saving. It wasn't. `agy` leaves cached tokens out of `input_tokens`, and Sentry's docs say the input total should include them. In all but one of the calls with cached tokens, the cached number was bigger than the "input" number, so it couldn't be a part of it. The second version just had more of its input cached. With the cached tokens added back, the same four runs used 270,205 and 159,677, then 168,553 and 164,635. The saving was gone.

**The second version hid a claim.** It couldn't finish until every number had a verdict. So it filed "91% of colleges leave out or understate what students will really pay" as `not_a_result`. That is a factual claim, and no saved file backs it up. The right answer is `no_evidence`.

**Some calls look like two.** In the full runs, four `chat` spans, all in version two, had 41,000 to 44,500 input tokens, about twice as many as the calls next to them. Where we saved `agy`'s own reply, it still said it took one turn. We think `agy` asked the model twice inside one call, but we can't see inside it to be sure.

This is the live v1 run. It records four verdicts, all "wrong", and stops. Nothing in it is red, and that's the problem: Sentry shows 0 errors for a run that skipped five numbers.

![Timeline of the live v1 run: 7 model calls, 144K tokens, 0 errors](https://raw.githubusercontent.com/anishmanchanda/show-your-work/main/screenshots/v1-timeline.png)

### 3. How we fixed it

**Stopping early:** `done` now checks the README itself and refuses while any number has no verdict. The refusal is recorded in the trace as a failed tool call with the missing numbers in the message, for example "no verdict yet for: 23; 104708". The agent reads that, fills the gaps and tries again. Verdicts of supported or wrong also need a quote that really is in the file.

**The hidden claim:** We wanted to know if the prompt or the tool description caused it. We took the exact moment from a saved trace and replayed it, changing one text at a time, twice each:

| What we changed | First replay | Second replay |
|---|---|---|
| Nothing | `not_a_result` | left the claim out |
| Tool description | `no_evidence` | left the claim out |
| Prompt | `no_evidence` | opened more files first |

For each change, the claim was judged in only one of the two replays, and both times the label was right. So either text could be the cause. We changed the prompt, because it's probably behind the skipping too: it asked about each number the README "claims as a result", and a government statistic isn't the project's own result. Now it asks about each number. Six replays are a small test, so we checked it with full runs. All three full runs of version three filed the 91% claim as `no_evidence`. All four runs of version two had filed it as `not_a_result`. Version three also opened the data file by itself and found the proof for two grade limits that version two had waved through as "not a result".

**The tokens:** We add the cached tokens back before sending the span, and we also save what `agy` said, so anyone can check the sum.

**What didn't get better:** All three versions caught all four planted mistakes, so our changes didn't improve that. In the timed runs, version three was slower: 134 to 160 seconds, against 109 to 125 for version one. We can't claim a token saving either. Version one's runs went from 140,972 to 270,205 input tokens, and version three's sit inside that range. The quote check is weak too: in one run, version three backed up "nine real colleges" with a quote that only shows where the list starts.

Here is the live v3 run at the moment it tried to stop too early. The red `done` was refused with "no verdict yet for: 23; 104708". The next call fills the gap, and the last `done` goes through.

![Timeline of the live v3 run with the refused done call selected](https://raw.githubusercontent.com/anishmanchanda/show-your-work/main/screenshots/v3-refused-done.png)

## Traces and Screenshots

![Token breakdown of one chat span: 23,990 input, of which 17,836 were read from cache](https://raw.githubusercontent.com/anishmanchanda/show-your-work/main/screenshots/v3-cached-tokens.png)

One `chat` span with its tokens split up: 23,990 in, and 17,836 of those came from the cache. This is the split Claude got wrong at first.

![AI Agents Overview dashboard: 16 model calls, 341,357 tokens, 15 tool calls](https://raw.githubusercontent.com/anishmanchanda/show-your-work/main/screenshots/dashboard-exact.png)

The dashboard after both live runs: 16 model calls, 341,357 tokens and 15 tool calls. Our own records add up to exactly the same.

**Watch out if you have little data.** About a minute later the same dashboard said 32 model calls, 690,408 tokens and 40 tool calls, and no agent runs, though nothing new had been sent. Every count was a multiple of 8, so our guess is that Sentry had started to estimate the totals from one record in eight. The pages for single runs stayed exact, so we used those.

![The same dashboard a little later: 32 model calls, 690,408 tokens, 40 tool calls, no agent runs](https://raw.githubusercontent.com/anishmanchanda/show-your-work/main/screenshots/dashboard-estimated.png)

## Bonus

**Broken tool calls:** the refused `done` calls are the useful ones. They're the agent being told it isn't finished. The v3 screenshot above shows one.

**Conversations:** each run shows up as one conversation. You can read it from the first file it opens to its last step.

![End of the v3 conversation: 21 verdicts, a refused done, one more verdict, then done](https://raw.githubusercontent.com/anishmanchanda/show-your-work/main/screenshots/v3-transcript.png)

**Wasted tokens:** the 18,195 tokens `agy` adds to every call. We can't remove them, but we can make fewer calls.

---

**How this was made:** Claude wrote the code, ran the experiments and drafted this post, under my direction. The token mistake described above was Claude's. Gemini, through `agy`, is the model inside the agent. The video is narrated by an AI voice, also made with Gemini. The four wrong numbers were planted on purpose, and the sample README is from my own project. We only tested this one README, so we don't know how well the agent does on others.
