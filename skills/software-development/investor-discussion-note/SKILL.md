---
name: investor-discussion-note
description: "Draft investor pre-meeting discussion notes for seed/Series A rounds: agenda-first structure, discussion questions framed for candid input, supporting context as reference material not pitch."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [investor, fundraising, seed-round, discussion-note, meeting-prep, feishu-doc]
    related_skills: [lark-base-api]
---

# Investor Discussion Note

Draft and publish pre-meeting discussion notes for investor meetings. Used when founders want to send structured context before a meeting — not a pitch deck, not a cold email, but a working document that frames the discussion and invites challenge.

## When to Use
- Upcoming meeting with a specific investor, existing or new
- Meeting is focused on a specific topic (business model, pricing, market entry)
- Investor already has background context (prior updates, pitch materials)
- Goal is candid dialogue, not a one-way presentation

## Document Structure (mandatory order)

```
1. Header: Company · Round · Meeting type · Date
2. Meeting Objective (1 paragraph — why this meeting, what we want from them)
3. Discussion Items (the agenda — questions first, context second)
   - Each item: topic heading + 3-4 specific questions with sub-bullets
   - Frame as "we want your input on X" not "here is X"
4. Supporting Context (reference material — comes AFTER discussion items)
   - Label sections A, B, C, D
   - Include data tables, unit economics, commercial status
   - This is what they read AFTER agreeing on what to discuss
```

**Critical format rule**: Discussion questions come FIRST, supporting context comes LAST. The common mistake is putting the context first and burying the questions — this turns a discussion note into a pitch document.

## Question Framing Principles

Good: "Have you seen this pattern work in B2G infrastructure in Asia?"
Good: "At what point does [our approach] become a risk?"
Good: "Is there a version of this where we [alternative]?"

Bad: "We believe our approach is the best because..."
Bad: "Our data shows X therefore Y"
Bad: Rhetorical questions that have obvious answers

Each discussion item should have 3 questions maximum. More than 3 signals you haven't prioritised.

## AquaOptima-Specific Structure (seed round)

Discussion items proven effective:
1. **Procurement bypass strategy** — Does subscription-first + deferred PF actually compress government procurement cycles? What are the failure modes?
2. **Pricing and channel economics** — HP-based tiers, partner net pricing (70%/63%), investor treatment of netted ARR
3. **Market-specific model question** — e.g. Taiwan consulting model exchange, ESCO resistance in SEA, national security eligibility constraints

Supporting context sections:
- A: Business model rationale (the "why" — not just "what")
- B: Pricing structure table
- C: Unit economics by tier (IRR/MIRR/payback)
- D: Commercial status since last update (keep brief — they already have the updates)

## Feishu Doc Publishing

Use the Feishu Docx API to create a formatted native document. Do NOT send markdown in a chat message and call it a "document".

```python
# Block types: h1=3, h2=4, h3=5, paragraph=2, bullet=12, ordered=13
# Always: add_blocks() with sleep(0.4) between calls to avoid rate limits
# Share with user after creating: drive permissions API, perm="full_access"

def h2(text):
    return {"block_type": 4, "heading2": {"elements": [
        {"type": "text_run", "text_run": {"content": text, "text_element_style": {"bold": True}}}]}}

def bullet(text):
    return {"block_type": 12, "bullet": {"elements": [
        {"type": "text_run", "text_run": {"content": text}}]}}

# Avoid smart quotes in Python string literals — use straight quotes or escape
# "get in the door cheap" → write as plain ASCII in code, Feishu renders fine
```

## Pitfalls

1. **Smart quotes / curly quotes in Python strings** cause SyntaxError — use straight quotes `"` or `'` in code, never `"` or `'`
2. **Structure inversion** — putting supporting context before discussion items turns it into a pitch. Keep questions first.
3. **Too many sub-bullets** — 3 questions per discussion item maximum. More = not prioritised.
4. **Repetition from prior updates** — the investor has already seen pipeline status. The commercial update section should be 4 bullets max, not a re-pitch.
5. **Feishu doc not shared** — always call the drive permissions API after creating. A doc the user can't open is useless.
6. **Date placeholder** — always leave [Date] for the user to fill in. Never invent a date.
