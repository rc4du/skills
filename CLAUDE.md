# AGENTS.md

Guidance for AI agents working on this repository.

## Git guidelines

- When commiting changes **invoke the `conventional-commit` skill** (`.claude/skills/conventional-commit`).

## Code style guidelines

### General guidelines

- When writing async code — FastAPI endpoints, outbox dispatching, gateway adapters, anything touching the event loop or concurrency — **invoke the `async-python-patterns` skill** (`.claude/skills/async-python-patterns`).
- When optimizing slow code, memory usage, or throughput/latency, **invoke the `python-performance-optimization` skill** (`.claude/skills/python-performance-optimization`) — profile first, don't guess.

### Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:

- State assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them—don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.
- Disagree honestly. If the user's approach seems wrong, say so—don't be sycophantic.

### Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:

- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it—don't delete it.

When your changes create orphans:

- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

**The test:** Every changed line should trace directly to the user's request.

### Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:

- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:

```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

### Comments

- Avoid multi-line comment blocks or docstrings. It's ok, only when WHY isn't obvious from code (hidden constraint, workaround, non-obvious invariant).
- Never explain WHAT code does — good names do that.
- Don't reference task/fix/caller context in comments (belongs in PR description, rots over time).