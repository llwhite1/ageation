# Lance integration roadmap

This fork keeps upstream `AgentsCreation/ageation` intact while we adapt the engine for Lance's future Manim CE video work.

## Direction

- Use **Manim Community Edition** for future projects.
- Treat existing ManimGL videos in `research_manim_videos` as legacy/reference artifacts, not the target backend for new work.
- Preserve ageation's core engine/content split: one engine clone drives sibling projects through `--project DIR`.
- Keep upstream-friendly fixes small and separate from our research/public-scholarship extensions.

## Why this fork matters for our workflow

Our prior local Manim work proved out a strong production pattern:

1. source-boundary memo or source packet,
2. storyboard / narration planning,
3. Manim render,
4. local TTS fallback through macOS `say`,
5. ffmpeg muxing,
6. contact-sheet visual QA,
7. verification memo with duration, codec, SHA-256, and source-boundary checks.

ageation contributes the missing reusable engine layer: project manifests, provenance hashes, review gates, scene/style helpers, language/layout linting, render/assemble tooling, and a repeatable concept → script → scene pipeline.

## Integration lanes

### Lane 0 — fork hygiene and low-risk fixes

- Keep `origin` pointed at `llwhite1/ageation` and `upstream` pointed at `AgentsCreation/ageation`.
- Keep small bug/docs fixes on focused branches.
- Run the lightweight no-render test/gate path before commits.

### Lane 1 — verification/reporting layer

Add tools that turn our prior verification habit into framework code:

- `tools/contact_sheet.py` — sample frames from each assembled video.
- `tools/verify_video.py` — ffprobe/decode check, codec/resolution/duration report, SHA-256.
- `tools/source_boundary_scan.py` — project-configured forbidden strings and public/private boundary checks.
- `make verify-video PROJECT=...` — write a markdown verification report next to the project artifacts.

### Lane 2 — Apple/macOS TTS provider

Add a no-key local voice route for draft or final local builds:

```yaml
project:
  voice:
    provider: apple
    rate: 165
```

Implementation principle from prior work: invoke `/usr/bin/say` with no explicit `-v` when the goal is the current macOS System Voice/Siri voice.

### Lane 3 — research/public-scholarship register

Add a register distinct from generic educational videos:

```yaml
project:
  shape: article
  register: research-public
```

Initial rules:

- mark claim posture clearly: submitted, accepted, published, speculative, teaching-only;
- avoid participant identities, institution identities, private paths, internal prompts, and unreviewed claims;
- prefer synthetic diagrams over screenshots of private repositories or manuscripts;
- include a source-boundary statement and verification report.

### Lane 4 — Markdown/source-packet input

Support first-class Markdown source packets, not only LaTeX:

```bash
uv run python tools/init_project.py ../source_packet.md --project ../project/ageation
```

This is the direct bridge for IJQM/JEE/BLANCO/GATO explainers, ENGR102 review packets, and transcript-derived source material.

### Lane 5 — multi-agent storyboard convergence

Codify the workflow used in the IJQM/JEE longform video:

```text
source packet
→ Agent A: public narrative/storyboard
→ Agent B: Manim visual storyboard
→ Agent C: QC/source-boundary pass
→ convergence memo
→ canonical concept/script
→ scene/render/verify
```

This can live as an ageation skill first, then graduate into tooling if it repeats.

## First pilot candidates

1. **ENGR102 Exam 1 review** — best for source-boundary and student-facing verification checks.
2. **IJQM/JEE teaser or longform** — best for research-public register and Apple TTS migration.
3. **A paper explainer** — best for ageation's intended LaTeX/article path.

## Working rule

When a repeated review note appears twice, promote it into a helper, lint, or verification gate. Avoid per-video patchwork when the failure mode is structural.
