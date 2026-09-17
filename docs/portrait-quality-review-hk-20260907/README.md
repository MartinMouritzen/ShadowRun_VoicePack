# Portrait quality review — 7 September 2026

Three current portraits were flagged with “bad quality. Needs more painted quality.” The latest was Hotel Security Guard 2; the other two were Constable Cheung and HKPF Captain 1. No other active flagged portraits remained after preparing these replacements.

All three have real dialogue and runtime portrait eligibility. Source dialogue and scene actors were checked. Cheung is actor 56204357643661b41e0076a3 in mc_a2_stationrun_s1, Captain 1 is actor 55bad8ff323431681900181b in a2_is0beltrust_s1, and the ork guard is actor 556f95a1323431f8060002cb in a2_is0beltrust_s1. The officers use the female elf police model; the guard uses OrkMaleSecurityGuard.

Generation used the connected Magnific portrait pipeline with model `gpt-2`, four individual generations at an estimated 100 credits each. Each prompt identifies the painting reference and character reference separately. The low-poly model was inspected for anatomy and clothing but was not submitted as a paint-style reference. The ork received a second refinement; both new ork options are available.

Prompts and reference roles are saved in [reviewed-prompts.json](reviewed-prompts.json) and [guard-refinement-prompt.json](guard-refinement-prompt.json), and with each image in the Voice Lab. Root references and generation history remain inspectable.

## Constable Cheung

Female elf with the confirmed green HKPF uniform, black segmented vest, narrow face, stray black hair strand and tense expression. Skin now has natural painted transitions; arbitrary forehead lines removed. Compact oval sunglasses replace the polygonal goggles. Face and demeanor remain distinct from the more mature, dismissive captain.

Recommended file: `games/srr-hk/portraits_ai/name_constablecheung_7c6de78f.png`.

## Hotel Security Guard 2

Male ork with blunt nose, heavy brow, projecting lower jaw, matching lower tusks and pointed ears; exact scene model supports the charcoal cap and silver-gray armor over ribbed black padding. Final refinement keeps his distinct face and costume, softens the coarse cheek patches, and improves painted skin/metal separation. The first repaint is retained as an alternative.

Recommended file: `games/srr-hk/portraits_ai/name_hotelsecurityguard@ork_7c6fbc18.png`.

## HKPF Captain 1

Female elf captain with green beret and shirt, black segmented armor, short fringe and pointed ears. Mature firm jaw, lifted chin and compressed mouth convey irritated authority. Organic painted facial volume and small, naturally fitted dark oval sunglasses replace the flat mask and swollen goggles.

Recommended file: `games/srr-hk/portraits_ai/name_hkpfcaptain_7c6d8df0.png`.

New files have no inherited human approval. The three recommendations appear as **unreviewed** in Portrait identities, including **New from your notes**, with a prominent replacement recommendation. Existing picks, old images, and the user’s original notes/verdicts were preserved.

The live browser check verified all three exact character names, prompts, model references, image URLs and unreviewed statuses; no JavaScript errors occurred. An isolated portrait-pack check validates the recommended images at game size without changing live selections or installing them.

The before/after contact sheet is `before-after.png`. Windows-accessible working copies and the same sheet are under `/mnt/c/Users/marti/.codex/visualizations/2026/09/06/01a0764f-d30d-74f2-a1b6-d3079928bb1e/portrait-quality-review-20260907/`.
