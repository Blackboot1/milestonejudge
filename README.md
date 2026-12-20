# MilestoneJudge — Freelance Milestone Adjudication on GenLayer

MilestoneJudge settles freelance milestone disputes on GenLayer: the contract
fetches the public deliverable, checks it against the criteria, and validators
agree on the verdict.

**Live demo:** https://blackboot1.github.io/milestonejudge/
**Contract (GenLayer Studio, chain 61999):**
`0xa893f8099bef5F95Fd892236889bfE8205342A49`
([explorer](https://explorer-studio.genlayer.com/address/0xa893f8099bef5F95Fd892236889bfE8205342A49))

## How it works

1. **Client opens a milestone** — `create_milestone(title, criteria)` with
   plain-language acceptance criteria, one per line (1–10 criteria).
2. **Freelancer submits the deliverable** —
   `submit_deliverable(milestone_id, url)` with a public URL (GitHub repo,
   live page, ...). The client cannot submit their own deliverable.
3. **Anyone adjudicates** — `adjudicate(milestone_id)`: the Intelligent
   Contract fetches the deliverable, an LLM assesses it criterion by
   criterion, and GenLayer validators must independently reach the same
   pass/fail breakdown before the verdict is recorded (equivalence principle —
   validators compare the breakdown, not the wording of the notes).
4. **Verdict on-chain** — accepted only if every criterion passes. The
   milestone stores the per-criterion breakdown with evidence notes plus a
   short rationale, so both sides see exactly which requirements were met.
5. **Reputation ledger** — `get_reputation(address)` /
   `get_reputation_board()` track each freelancer's adjudicated milestones,
   accepted count, acceptance rate and criteria pass rate across clients.

Views: `get_milestone(id)`, `list_milestones()`, `get_reputation(address)`,
`get_reputation_board()`.

## Demo verdict already on-chain

Milestone #1 ("Demo: ship the ScoreCast prediction game") was adjudicated
against the public deliverable https://github.com/Blackboot1/scorecast and
**accepted 3/3 criteria**, with the freelancer's reputation entry showing
1 accepted / 1 adjudicated (100% acceptance rate). Read it back with
`get_milestone(1)` or open the frontend — no wallet needed.

## Repository layout

- `contracts/milestone_judge.py` — the Intelligent Contract (original code).
- `tests/direct/` — direct-mode tests with web + LLM mocked (8 tests).
- `frontend/` — Next.js static export; reads without a wallet, writes via
  MetaMask on GenLayer Studio.

## Run the tests

```bash
python -m pytest tests/direct -q
genvm-lint check contracts/milestone_judge.py
```

## Build the frontend

```bash
cd frontend
npm install
NEXT_PUBLIC_BASE_PATH=/milestonejudge npm run build
```
