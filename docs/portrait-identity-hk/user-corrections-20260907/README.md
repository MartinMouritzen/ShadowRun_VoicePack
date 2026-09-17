# User portrait corrections — 7 September 2026

Processed 23 saved correction requests. Each was read with its source dialogue, design brief, current portrait, original references and available actor model. Minor edits preserved the existing identity; failed style passes were redesigned or repainted and inspected again. There were 46 generation attempts across Magnific Seedream 4.5, Seedream 5 Pro and GPT 2. One timed-out creation was recovered using its saved provider ID.

**Generation stopped after the user identified an incorrect scope:** bark-only characters never display portraits. 77 bark-only designs and two Lab-only illustrations were excluded. Of the 23 alternatives generated in this batch, **12 remain eligible** under **New from your notes** and return to **Not reviewed**; 11 are archived, including nine bark-only portraits. The complete portrait review queue now contains 138 dialogue designs. No further generation was performed. Review buttons target the new image; old image verdicts and notes remain separate. No portrait selection or live pack was changed by this batch.

- `input.json`: source briefs, reference ancestry and original user review snapshot.
- `plans.json`: per-character reasoning and initial custom prompts.
- `final-prompts-and-reviews.json`: exact final prompts, reference paths, models, and individual visual reviews.
- `visual-review.json`: recommended generation round and review notes.
- `published.json`: original/new file pairs.
- `completion.json`: final audit of requested corrections and changes during the batch.

Full-resolution PNGs are stored in `games/srr-hk/portraits_ai/`. Windows-accessible review copies and three before/after contact sheets are in `/mnt/c/Users/marti/.codex/visualizations/2026/09/06/01a0764f-d30d-74f2-a1b6-d3079928bb1e/portraits/user-corrections-20260907/`.

Failed/intermediate generations remain in the generation journal as superseded, and are not selectable. The 12 eligible final alternatives are selectable but do not inherit earlier approvals. Excluded images and their reviews are retained as archived history; they are absent from review and future packs, and cannot trigger generation. Root reference images and each exact generation prompt are available on the identities page.

`excluded-no-runtime-portrait.json` records each excluded design and the previous scope. Runtime pack exclusion, API rejection, full-batch preflight rejection, exact character names, hover dialogue previews, and the one-click painted-quality correction were validated without paid image calls.
