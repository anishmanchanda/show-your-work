# Disclosures

- **Claude wrote the code, ran the experiments and wrote the text here**, including the draft post and the video script, under Anish's direction. Anish is responsible for what gets published.
- **The video is narrated by an AI voice**, made with Google Gemini. Claude wrote the script.
- **The agent's model is Gemini.** It runs as `gemini-4-hydrogen-low` through the `agy` command line. `agy` adds its own instructions to every call, and we can't see or remove them. It also doesn't tell us the exact model that answered, so our traces repeat the name we asked for.
- **We planted the four wrong numbers** in `sample/README.md`. `answers.json` lists them with the right ones, and it sits outside the folder the agent can read. The agent isn't told that any numbers were changed.
- **The sample is Anish's own project**, The Catch. We copied its README, one data file and two result files. Nobody else's work was changed.
- **Every run is kept**, including the ones we didn't like. Runs named `before-*` and `after-*` came first. Some of them ran at the same time, so we don't use their timings. In `before-1` and `before-2` we corrected the token count after the run, and each file has a note saying so.
- **The third version was picked with six replayed model calls**, saved in `results/probes/`. Two had the old wording, two a new prompt and two a new tool description. The claim was only judged in one replay of each pair.
- **Token counts:** `agy` doesn't explain its token fields. We add its cached tokens to its input tokens, because in all but one call the cached number is bigger than the input number and can't be part of it. In the exception (`cleanC-1-v2`, fifth call) adding them is our best reading. We corrected `before-1` and `before-2` the same way.
- **We only tested one sample.** The changes were made while looking at it, so the results don't show how well the agent does on other projects.
- **Sentry:** two runs went live to Sentry on 25 December, `sentry-20261225-150939-1-v3` and `sentry-20261225-151311-1-v1`. No old run was replayed. The pictures in `screenshots/` are Sentry's own pages with the side menus cropped off.
