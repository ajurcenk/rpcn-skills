# Answering a component question

Read this at Step 3, with the facts files. Every claim in the reply comes
from Step 2's `rpcn_check` output on the user's binary, or from a curated
fact that applies to it. Anything else is `not known`: never a guess, and
never the model's memory, even for a component it seems to know well.

## Labels

Each claim carries at least one label, in square brackets:

- `[binary <version>]`: what Step 2's `list`, `fields` or `lint` showed,
  with `<version>` the `binary.version` from Step 1. That covers whether a
  component or field exists, a field's type, default, required, advanced
  and deprecated flags, and the first line of its description (quote it).
- `[curated fact <id> <low>–<high>]`: one entry of `caches.md`, with
  `<id>` its `### <id>` heading and `<low>–<high>` its **Applies to** range,
  an en dash between them. For example `[curated fact
  dedupe-redpanda-lets-repeats-through 4.100.0–4.123.0]`.
  A failure mode in `failure-modes.md` or `failure-modes-design.md`
  takes the same shape, `[curated fact <its ## title> <low>–<high>]`,
  with the range the entry states: from 4.100.0 up to its **Fixed in**
  (that version excluded), or `4.100.0–open` when it is `open`.
- `[not known]`: nothing above settles it (Gaps, below).

No other label. A claim that two sources back carries each of their labels.

## Which facts apply

- A `caches.md` entry applies only when `binary.version` is inside its
  **Applies to** range, both ends included, compared part by part as
  numbers. Outside the range the entry is unused: don't state its claim;
  that claim is `[not known]`, and what would settle it is the fact
  proved on `<version>`.
- A failure mode applies while `binary.version` is below its **Fixed in**,
  or when that is `open`.
- A fact whose **Proof** is a source reading (always about a component
  on `outside-services.md`) is read from the source, not run: say so
  beside its label, and claim no more than its **Claim**.
- State a fact's **Claim** and nothing more: no step beyond what it says.
  A recommendation is yours, never a fact's, and it names the fact it
  rests on.
- Cite each `caches.md` fact you use once, after its first label, as
  (`<file>`, `<id>`): for example (`caches.md`,
  `dedupe-redpanda-lets-repeats-through`). That is where the user can
  read it.

## A cache to back a `dedupe`

`caches.md` sorts caches under "Drops repeats", "Drops repeats only with
a caveat" and "Lets every repeat through".

- A cache under "Lets every repeat through" can't back a `dedupe`. Say
  so plainly: every repeat passes through. For `redpanda` that is
  (`caches.md`, `dedupe-redpanda-lets-repeats-through`), and its topic
  needs (`caches.md`, `redpanda-cache-reads-the-whole-partition`) are
  worth a line when the user wants to use it for lookups instead.
- An alternative you suggest must have a `*-drops-repeats` entry, such as
  (`caches.md`, `dedupe-redis-drops-repeats`), and be in Step 2's `list
  caches`. Never suggest `ristretto` (`caches.md`,
  `dedupe-ristretto-lets-repeats-through`) or `noop` (`caches.md`,
  `dedupe-noop-lets-repeats-through`).
- A cache that outlives the pipeline, suggested for a `dedupe`, carries
  the at-least-once warning (`caches.md`,
  `dedupe-outlasting-cache-breaks-at-least-once`).
- A cache with a caveat entry, such as `mongodb` (`caches.md`,
  `dedupe-mongodb-needs-a-unique-key-field`), is suggested only with its
  caveat.
- A cache with no entry: whether it drops repeats is `[not known]`.

## The reply

1. One line that restates the question, naming the components.
2. The answer first, in a sentence, then each claim with its label.
3. For each `[not known]` claim: what would settle it, then its issue
   text (Gaps).
4. When the user goes on to build, change or test a pipeline: the
   sibling from SKILL.md's Next.
5. A last line: `Checked on Redpanda Connect <version>:` the
   `rpcn_check` calls run and the facts files read.

Never run anything against the user's brokers, databases or cloud
stores. When only such a check would settle a claim, you may offer its
exact config for the user to run themselves; the claim stays `[not
known]` until they do.

## Gaps

A `[not known]` claim names what would settle it: a binary test, a
curated fact proved on `<version>`, or the component's source at
`v<version>`. Then it offers this issue text, in a fenced `text` block,
ready to paste:

```text
Title: rpcn-explain can't settle: <the claim, in a few words>

Question: <the question, with no secrets, hosts or config values>
Redpanda Connect: <binary.version>
Checked: <the rpcn_check calls run, the facts files read>
Not known: <the claim>
Would settle it: <what would settle it>
```

Say the user may file it at
https://github.com/ajurcenk/rpcn-skills/issues/new if they choose.
Nothing is filed or logged for them. Headless, the issue text stays in
the reply, and the claim is an `open_questions` entry
(`references/status-block.md`).
