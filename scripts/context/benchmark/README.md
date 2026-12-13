# Context-layer benchmark for the marketplace: baseline (2026-12-10)

## Question

Before any context-layer code is built: how well does a coding agent with only read, search and
the shell already answer structural, history and change-planning questions about this repository?

## Method

- **Questions.** Ten, with an answer key (`questions.json`): four structural, three on recorded
  decisions, three multi-step change plans. Written by an agent that read only tracked files at the
  pinned commit and never saw any context-layer design. Every key item was then re-derived by
  command by the maintainer session (two derivations). The key was frozen by hash before any run (the hash is in
  `questions.json` under `frozen`; the tracked copy was reformatted afterwards and carries one
  adjudication, so its own hash differs).
- **Pinned code.** Commit `de7c6a21e`, in a detached clone with no installed dependencies, no
  tracker database and no untracked build output.
- **Arm.** `baseline`: three fresh headless sessions on the same model, same prompt
  (`prompt.txt`), tools allowed: Read, Grep, Glob, Bash. `recipe.md` has the command.
- **Scoring.** An independent agent applied `scorer.md` and each question's own rule. Verdicts are
  in `scores-baseline.json`. Raw answers and session streams are kept outside the repository.

## Results

| Run        | Correct | Partial | Wrong | Tool calls | Time s | Tokens in | USD   |
| ---------- | ------- | ------- | ----- | ---------- | ------ | --------- | ----- |
| baseline-1 | 10/10   | 0       | 0     | 49         | 241.6  | 7,498,950 | 1.843 |
| baseline-2 | 10/10   | 0       | 0     | 48         | 284.4  | 7,584,255 | 1.526 |
| baseline-3 | 10/10   | 0       | 0     | 59         | 265.6  | 8,677,750 | 1.66  |

Every tool call in every run was a shell command. No session called the knowledge base, although
its server was connected.

## What we learned

1. **These questions have a ceiling.** Read, search and the shell gave 30 correct answers out of 30. No index can improve accuracy on this set. The same thing happened in the Slack-channel
   repository's first round.
2. **The repository already answers the impact question.** All three sessions read the
   change-impact policy file and two ran `check-changed.mjs --explain`; both were built for people.
   That is the "which jobs and commands does this path need" verb, already shipped.
3. **The cost is about four and a half minutes and $1.70 for ten questions**, roughly 50 shell
   calls. That is the only number a context layer could still improve here.
4. **The sessions were right where the guides were wrong.** At the pinned commit the agent guide
   named three curated sources (the data has four), listed a workflow file that no longer exists
   and described a reviewer that has not posted since August. All three runs answered from the data
   and flagged the disagreement, because the questions told them to check it. A session that is not
   told to check will repeat the guide.
5. **The knowledge base was the weak side.** On the three history topics, search returned no
   current answer in the top ten for two of three before a truth-up the same day (counts only;
   the record is private).

## Decisions taken from this

- The marketplace relationship index and the shared code-index profile are **not built now**. They
  would be justified by accuracy, and there is no accuracy to gain on this set.
- Effort goes to what the run exposed: guide statements that drift from the code get a
  deterministic check, and the knowledge base's marketplace memories get the truth-up.
- A harder second round, built from real change tasks that went wrong, is the trigger for
  revisiting the index.

## Running another arm

Run it at the pinned commit, in a clone that does not contain this directory: the answer key is
tracked here, so a session answering from a later checkout could read it. A second round needs new
sealed questions.

## Limits

Three runs, one model, ten questions, one author of the key. The key had one imprecise item (Q1,
see `adjudications` in `questions.json`); no verdict depended on it. The headless sessions inherit
the maintainer's user-level settings and global instructions.
