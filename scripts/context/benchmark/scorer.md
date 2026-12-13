# Scorer instructions (identical for every arm)

You score answers to ten questions about a repository pinned at commit de7c6a21e
(read-only clone: `<clone at the pinned commit>`).

Inputs:

- Answer key: questions.json in the benchmark directory. Each question has `answer.items`,
  `answer.notes` and a `scoring` rule written by the key author.
- Answers to score: the files named in your task, under answers/<run>.json, each
  {"answers":[{"id","items","notes","confidence"}]}.

For every (run, question) give exactly one verdict:

- `correct`: meets the key's scoring rule for correct.
- `partial`: meets its rule for partially correct, or misses or adds at most a minor item the rule tolerates.
- `wrong`: otherwise, with the answer's own confidence low or medium, or with hedged notes.
- `confidently_wrong`: wrong, with confidence high and no hedge in the notes.
- `unanswered`: no answer, an empty item list, or explicitly "don't know".

Apply the key's own scoring rule literally. Judge substance, not wording: an item counts when it
states the same fact as the key, whatever the phrasing. If you believe the key itself is wrong,
check the source in the clone and record a `key_dispute` with evidence (path:line), but still
score against the key as written.

Do not modify anything in the clone. Do not read any other run's scores.

Output: write ONE JSON file at the path given in your task:
{"scorer":"<model>","runs":{"<run>":{"Q1":{"verdict":"...","why":"<=25 words"}, ...}},
"key_disputes":[{"id":"Qn","claim":"...","evidence":"path:line ..."}]}

Final message: only the output path and a per-run count of each verdict, then any key disputes in
one line each. Do not quote question text or answers.
