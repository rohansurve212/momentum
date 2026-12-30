# Agent log

One row per mistake a coding agent made that cost time. Review every Friday. When the same kind of mistake appears twice, add a rule to CLAUDE.md/AGENTS.md, a skill, or an automated check, and note it in the last column.

- The spec named a filename where a revision id belonged (0001_initial_empty_revision vs 0001_initial). The agent caught it. This one is a spec mistake, not an agent mistake, and the lesson is to check revision ids against the actual file.
- The first version of the UTC test only proved the setting worked when the server wasn't already in UTC. That's a good example of asking "would this test fail if the code were removed?"
- Size estimates: screen slices ran 30–60% over (S11, S12, S13). Ask for a split when an estimate is over 300.
- Spec mistakes caught by the agent: the revision id vs filename (S1), the repo path differences, the missing activity list in the preview (S13). Lesson: check specs against the repo before starting.
- Tests that would pass for the wrong reason: the UTC test (S1), Alembic's logging silencing the app's logger (S4), the S5 atomicity resting on call order. Lesson: ask "would this test fail if the code were removed?"
- Security reviews: mapping each rule to its test (S4) made them fast.
- Privacy checks: planting deliberate leaks (S11) proved the privacy test actually works.
- Multi-line curl pastes broke three times. Use single-line commands.
