---
type: Concept
okf_version: "0.3"
title: "Bounded Autonomy and OKF v0.3 Trust Tiers"
trust_tier: machine-confirmed
sources:
  - "karpathy2026llmwiki"
tags:
  - "methodology"
  - "no-ai-slop"
stale_after: "2027-11-27"
---

# Bounded Autonomy and OKF v0.3 Trust Tiers

Deterministic pipelines stage Zotero metadata, six-color highlights, and PDF text into immutable `raw/`. LLM agents compile concise OKF v0.3 cards in `wiki/` using edit-over-add search first [@karpathy2026llmwiki].

## Verification Contract

- Only a human researcher can promote a card to `human-reviewed` with a canonical SHA-256 body hash.
- Any subsequent agent edit invalidates the hash and requires re-verification in [[review-queue]].
- See [[wiki/index|Wiki Root]] and [[figures/index|Figure Vault]].

## Symbolic Break-Even Probe

```sympy
import sympy as sp

N, C_query, C_cached, C_ingest = sp.symbols("N C_query C_cached C_ingest", positive=True)
breakeven = sp.solve(sp.Eq(N * C_query, N * C_cached + C_ingest), N)[0]
assert breakeven.subs({C_query: 10, C_cached: 1, C_ingest: 54}) == 6
print(f"Break-even queries: {breakeven}")
```
