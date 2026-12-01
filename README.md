# hermes-mentors

One skill for Hermes Agent that researches a person's public work and builds a sourced skill from it, and a check that every quotation in that skill is word for word in the fetched sources.

The idea and the outline of the request come from "How to Install Genius Into Grok Bot" by Liam (@liam_fallen), 27 Nov 2026: https://x.com/liam_fallen/status/2126352203266863427. The wording here is our own, and this project is not affiliated with or endorsed by its author.

## Install

```
git clone https://github.com/nsollazzo/hermes-mentors
```

Add the clone's `skills` folder to `skills.external_dirs` in `~/.hermes/config.yaml`; the skill `mentors` is then in the skill list.

```yaml
skills:
  external_dirs:
    - <path to the clone>/skills
```

The check needs `/usr/bin/python3` (3.9 or newer) and nothing else.

## Use

```
add <name> [about: <who they are>] [for: <what the user wants help with>] [library: <path>] [budget: <minutes>]
```

Example: `add Ada Example about: a made-up bridge engineer for: planning a load test budget: 60`

The library defaults to `~/mentors`. The skill goes to `<library>/skills/<skill name>/`, the fetched text to `<library>/research/<slug>/text/`.

## What it ships, and what it does not

- It ships one skill and one script. It ships no skill about any person and no text fetched from anywhere.
- What you build stays on your machine, in the library folder. Sharing a built skill is your decision and your responsibility. The saved source text belongs to its authors and is not for republishing.
- It is meant for people with published professional work. It is not for private individuals.
- A built skill speaks about the person in the third person, does not imitate them, and never claims they reviewed or endorsed anything. It is not affiliated with anyone a skill is built about.
- It follows the fetch rules of the skill: no login, no paywall bypass, no download of a book or a paid course.

## The quotation check

```
usage: check_quotes.py <skill folder> --text <folder of fetched text> [--min-words N] [--where]
```

It reads every `.md` file in the skill folder and every file in the text folder. A quotation is a span in double quotes on one line with at least N words (default 5); it must occur word for word in one fetched file. Code spans (one or more backticks) and fenced blocks are skipped. A line with an odd number of quote marks fails, because its quotations cannot be paired.

- `OK: <n> quotations checked, 0 not found` (exit 0): every quotation was found.
- `FAIL: <k> of <n> quotations not found` (exit 1): the lines above it name each one that was not found. When lines have an unpaired quote mark, each is named too and the last line ends `, <m> lines with an unpaired quote mark`.
- `--where` adds, for each quotation found, a line `<file>:<line>: found in <text file>` (`(+<k> more)` when other files hold it), so a reader can see whether a source of the person's own backs it.
- A missing argument, a missing folder, a bad `--min-words` or `--where` given twice prints the usage line (exit 2). So do text and skill folders where one contains the other (a second line says so).

The check cannot tell whether a paraphrase is fair or who said the words, and two stray quote marks on one line can still hide a quotation between them.

## Status

Experimental. In two small blind comparisons a skill built with an earlier wording of this request did not reliably beat the same bot without it, and the two judges disagreed. In one use on real work, two reviews made with a built skill proposed checks that two reviews made without it did not, and the reverse was also true. An earlier and much larger generator was dropped after it did no better than this short request.
