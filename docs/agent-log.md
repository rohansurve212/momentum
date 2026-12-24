# Agent log

One row per mistake a coding agent made that cost time. Review every Friday. When the same kind of mistake appears twice, add a rule to CLAUDE.md/AGENTS.md, a skill, or an automated check, and note it in the last column.

- The spec named a filename where a revision id belonged (0001_initial_empty_revision vs 0001_initial). The agent caught it. This one is a spec mistake, not an agent mistake, and the lesson is to check revision ids against the actual file.
- The first version of the UTC test only proved the setting worked when the server wasn't already in UTC. That's a good example of asking "would this test fail if the code were removed?"
