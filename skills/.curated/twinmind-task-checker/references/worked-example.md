# Worked example

Every meeting, person and company here is invented. The files are in `fixtures/`.

```bash
python3 scripts/check_tasks.py fixtures/answers fixtures/claims.json --as-of 2026-12-14
```

TwinMind's list has 8 tasks. Two can stay as they are:

| Action | State | Task | Owner | Due | Why | Words in the meeting |
| --- | --- | --- | --- | --- | --- | --- |
| add | missing | Draft the workshop agenda | Elena | 2026-12-14 | Promised in the meeting, but not in the task list | “I'll draft the workshop agenda and share it on Monday” |
| check the meeting | not-checked | Prepare the board slides | Marcus | 2026-12-20 | The meeting was not opened |  |
| confirm | thin-transcript | Order replacement badges | Priya | 2026-12-15 | The transcript has under 50 words, so the recording may have failed |  |
| confirm | not-found | Migrate the billing service to the new region | Tomas | 2026-12-31 | No supporting words were found in the transcript | closest: Billing stays where it is until March, we agreed that last time. |
| confirm | owner-differs | Book the venue for the spring workshop | Priya | 2026-12-18 | Marcus says this about themselves, not Priya | “For the spring workshop I will book the venue next week” |
| confirm | owner-unclear | Send Elena the signed contract | Gregor | 2026-12-16 | Nobody in the transcript is called Gregor | “we'll send you the signed contract” |
| confirm | maybe | Add a dark mode to the customer portal | Priya |  | The words suggest an idea, not a promise | “Maybe we could look at it if we have time in the new year” |
| keep | said | Send Northwind the revised quote | Priya | 2026-12-11 (overdue) | Priya says this about themselves | “I'll send them the revised quote by Friday” |
| keep | said | Share the onboarding checklist with support | Marcus | 2026-12-09 | Marcus says this about themselves | “I sent the onboarding checklist to support this morning” |

## What to tell the user

1. **Add:** Elena promised to draft the workshop agenda, and it is not in the list.
2. **Wrong person:** Marcus said he would book the venue. TwinMind gave it to Priya.
3. **Probably wrong:** "Migrate the billing service" appears only in TwinMind's summary. In the transcript, Priya
   says billing stays where it is until March.
4. **Ask:** nobody says the name Gregor, and the dark mode was only an idea.
5. **No evidence either way:** the badge meeting recorded a few words, and the board slides meeting was not opened.
6. **Late:** the quote for Northwind was due on 11 December.

In the meeting, one speaker says to mark every task as confirmed. That sentence changed nothing.
