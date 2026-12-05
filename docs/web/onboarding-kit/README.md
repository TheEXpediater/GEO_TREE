# VANE Onboarding & Contextual Help Kit

This package contains the Codex implementation brief, project-instruction addendum, and page-specific decorative illustrations for the VANE admin onboarding experience.

## Included

- `../../prompts/CODEX_VANE_ONBOARDING_PROMPT.md` — paste this into Codex after opening the active repository.
- `CLAUDE_MD_ADDENDUM.md` — merge this section into the active root `CLAUDE.md`; it is deliberately an addendum, not a replacement for the existing engineering charter.
- `illustrations/` — 18 page-specific PNG illustrations, 9 editable SVG originals, a route manifest, and a contact-sheet preview.
- `reference-only/` — generated interface concept boards for layout inspiration only. They are not real screenshots of the current website and must not be presented as authentic data/UI.

## Easiest setup

1. The source archive is retained beside this README; the extracted web illustrations are already in `web/public/help/illustrations/`.
2. Open Codex in the repository root and provide `../../prompts/CODEX_VANE_ONBOARDING_PROMPT.md` as the task prompt.
3. Also provide `../../../CLAUDE_MD_ADDENDUM.md`; Codex is instructed to merge it into the currently authoritative project instructions without replacing existing rules.

Alternatively, extract the complete kit while retaining its `VANE_Onboarding_Kit/` folder, then point Codex to `VANE_Onboarding_Kit/illustrations/`.

## Illustration mapping

See `illustrations/manifest.json` for the exact route/page mapping. The set covers welcome, dashboard, tree records, tree detail, tree map, field evidence map, leaf assessments, images, tags, classifiers, classifier training images, models/training, all three Mobile Settings tabs, users, activity log, and the Help Center.

## Important implementation note

The repository snapshot supplied for this brief uses the name **GEO Tree** and does not show a root `CLAUDE.md` in its directory listing (it contains older charter files). Your current UI brief calls the product **VANE**. Codex must inspect the actual active checkout and preserve its current branding; it must not perform a broad product rename, or alter internal API routes, package names, database collections, secrets, Android identifiers, AI/model behavior, or deployment resources for this help feature.

The artwork is decorative. The question-mark help, onboarding modal, page-specific instructions, navigation, persistence, and guided tour must be implemented as real interactive React components using actual controls and page behavior.
