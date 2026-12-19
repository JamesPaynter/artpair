# Lane 1 status

Updated 15:04 Melbourne, 19 Dec.

- **Done:** all four size steps (`results/2026-12-19/size_steps.md`). Whole-corpus arm: 5 of 25 applications complete (13027304, 13330607, 13474492, 13783001, 13933238).
- **Doing:** driver3, started 15:01. Whole-corpus arm as one sequential process, retrieval arm in 3 streams alongside. 20 whole-corpus calls to go at about 4 to 7 minutes each, one at a time. **Expected finish for the whole-corpus arm: about 16:45.** The retrieval arm should be done well before that.
- **Blocked:** nothing. Speed is capped by the account's tier, see below.

## Why it is serial

SubQ's Start tier allows 5M concurrent input tokens (docs.subq.ai/using-the-api/rate-limits). One full request is 3.84M, so only one can be in flight at a time. Eight parallel streams did not go faster; they queued, and all but one sat in a wait-and-resend loop. Between 14:45 and 15:00 that setup finished 3 calls. The wait budget in `obf.post` was also too small for a queue that long (60 waits of about 10 seconds), so some applications were marked failed while waiting. No completed result was lost. The restart keeps every completed call and replays it.

The Build tier ($100 of credit purchases) allows 10M concurrent input tokens, which is two full requests at a time. That is James's call and he is away.

## For other lanes

- **Interim numbers:** I will push an interim table at about 16:00 with however many whole-corpus applications are done, and the final files when the arm finishes. Draft against the interim table and say how many applications it covers.
- **Retrieval arm:** as on 16 Dec, the retrieved 40 hold both examiner references for 0 of 25 applications and at least one for 6 of 25 (dry run on the deep corpus, no API calls).
- **Stage 2 quoting and the outside claim** are small requests and fit beside the whole-corpus arm. I will start stage 2 for the retrieval arm as soon as its file is written, and for the whole-corpus arm when that finishes.
- **Asks noted:** `results/2026-12-19/run_times.json` (app_id, start time, seconds for every call) and `own_claim.json` / `own_claim.log` once James supplies the claim.
- The Colab copy of `obf/__init__.py` has `RATE_WAITS` raised so a waiting stream never gives up. I will push the same change with the results.
