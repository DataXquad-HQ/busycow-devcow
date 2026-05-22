# Financial Model Feedback Review Workflow

## Overview
When a user provides a list of feedback comments on a financial model, DO NOT turn them all into tasks immediately. First evaluate each comment critically, then classify before planning.

## Classification Categories

### ✅ Fix — Clear errors or logical corrections
- Formula linkage errors (cell pointing to wrong row/sheet)
- Duplicate labels
- Missing formulas (should be calculated, is hardcoded)
- Wrong input values (confirmed by founder)
- Missing data (FX rate for a market you operate in)

### 🤔 Investigate First — Valid concern, not necessarily wrong
- MIRR > IRR → check reinvestment rate assumption first
- FX rate gap → compare vs current spot before changing
- Engineer salary → check current model value before assuming it's off
- Tier classification (T3/T4) → flag as assumption, not hard-change
- Grant dependency → add sensitivity note, don't remove from model
- Cash balance concern → add deployment schedule note, don't change the number

### ❌ Reject / Low Priority — Not worth changing
- "Gap is only 15" type complaints about scenario spreads → widening artificially is bad modelling
- "Should keep growing" → check if there's a business justification for the cap first
- "Working capital may be insufficient" → run the burn analysis before flagging

## Workflow Steps
1. Read all comments
2. Classify each as Fix / Investigate / Reject with explicit reasoning
3. Present classification to user for confirmation
4. Only then create the task plan
5. In the plan, explicitly note which items require investigation before action

## Anti-patterns
- Do NOT turn every comment into a task automatically
- Do NOT change numbers "to look better" without business logic
- Do NOT remove grants/assumptions that reflect reality just because they'll "be challenged"
- DO flag investor-optics issues as note/sensitivity additions, not model changes

## Example Good Classification Output Format

| # | Item | Category | Reasoning |
|---|------|----------|-----------|
| 1 | Y2 EBITDA identical for Base/Target | ✅ Fix | Formula pointing to wrong row — confirmed bug |
| 2 | MIRR > IRR | 🤔 Investigate | Mathematically possible if reinvestment rate > cost of capital — verify formula first |
| 3 | Base cap at 70, gap only 15 | ❌ Reject | 21% upside spread is reasonable for hardware-constrained business |
