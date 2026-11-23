# Domain Docs

## Before exploring

Read the root `CONTEXT.md` and any decisions in `docs/adr/` relevant to the
area being explored. If a file or directory is absent, proceed silently;
domain-modeling can create documentation when terms or decisions are resolved.

## Layout

This is a single-context repository: the domain glossary lives in the root
`CONTEXT.md`, and architecture decision records live in `docs/adr/`.

## Use the glossary's vocabulary

Use the terms defined in `CONTEXT.md` in issues, proposals, hypotheses, and
tests. Avoid synonyms the glossary explicitly rejects. If a needed concept is
missing, reconsider the terminology or note the gap for domain-modeling.

## Flag ADR conflicts

Explicitly surface any proposed work that contradicts an existing ADR,
including the reason for considering a change.
