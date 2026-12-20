# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

import json
from dataclasses import dataclass
from genlayer import *
import genlayer.gl.vm as glvm


@allow_storage
@dataclass
class Milestone:
    id: u256
    client: Address
    freelancer: Address
    title: str
    criteria: str  # newline-separated acceptance criteria
    deliverable_url: str
    status: str  # open | submitted | accepted | rejected
    breakdown: str  # JSON list of {"criterion", "pass", "note"}
    rationale: str
    criteria_total: u256
    criteria_passed: u256


@allow_storage
@dataclass
class Reputation:
    adjudicated: u256
    accepted: u256
    criteria_passed: u256
    criteria_total: u256


ZERO_ADDRESS = Address("0x0000000000000000000000000000000000000000")


class MilestoneJudge(gl.Contract):
    """Neutral adjudicator for freelance milestone disputes.

    A client opens a milestone with plain-language acceptance criteria
    (one per line). A freelancer submits a public deliverable URL (a GitHub
    repository, a live page, ...). Anyone can then trigger adjudication:
    the contract fetches the deliverable, an LLM assesses it criterion by
    criterion, and validators must independently reach the same pass/fail
    breakdown before the verdict is recorded (equivalence principle —
    validators compare the pass/fail array, not the wording of the notes).

    The milestone is accepted only if every criterion passes. Each verdict
    stores the per-criterion breakdown plus a short rationale, and a public
    reputation ledger tracks every freelancer's adjudicated milestones,
    accepted count and criteria pass rate across clients.
    """

    milestones: TreeMap[u256, Milestone]
    reputation: TreeMap[Address, Reputation]
    next_id: u256

    def __init__(self):
        self.next_id = u256(1)

    # ---------- internal helpers ----------

    def _criteria_list(self, criteria: str) -> list:
        return [line.strip() for line in criteria.split("\n") if line.strip()]

    def _get(self, milestone_id: int) -> Milestone:
        key = u256(milestone_id)
        if key not in self.milestones:
            raise gl.vm.UserError("milestone not found")
        return self.milestones[key]

    def _assess(self, milestone: Milestone) -> dict:
        criteria = self._criteria_list(milestone.criteria)
        url = milestone.deliverable_url
        title = milestone.title

        def leader_fn() -> dict:
            page = gl.nondet.web.render(url, mode="text")
            numbered = "\n".join(
                f"{i + 1}. {criterion}" for i, criterion in enumerate(criteria)
            )
            prompt = f"""You are a neutral adjudicator for a freelance milestone dispute.

Milestone: {title}
Deliverable URL: {url}

Acceptance criteria:
{numbered}

Deliverable content fetched from the URL:
{page[:12000]}

Judge ONLY from the fetched content. A criterion passes only if the
content clearly shows it is met; if the content does not show it, it fails.

Reply with ONLY a JSON object, no other words:
{{"results": [{{"pass": true or false, "note": "short evidence, max 15 words"}}],
  "rationale": "one or two sentences summarizing the verdict"}}
The results list must have exactly {len(criteria)} entries, in criteria order."""
            result = gl.nondet.exec_prompt(prompt, response_format="json")
            results = result.get("results", [])
            if len(results) != len(criteria):
                raise gl.vm.UserError("assessment did not cover every criterion")
            # Every pass value must be a JSON boolean. Never coerce:
            # bool("false") is True, so a string verdict would silently
            # accept a milestone the assessor meant to reject.
            for entry in results:
                if not isinstance(entry, dict) or type(entry.get("pass")) is not bool:
                    raise gl.vm.UserError(
                        "each assessment pass value must be a JSON boolean"
                    )
            return {
                "passes": [entry["pass"] for entry in results],
                "notes": [str(entry.get("note", ""))[:200] for entry in results],
                "rationale": str(result.get("rationale", ""))[:500],
            }

        def validator_fn(leader_result) -> bool:
            if not isinstance(leader_result, glvm.Return):
                return False
            mine = leader_fn()
            # Validators must agree on the pass/fail breakdown itself;
            # note wording may differ between validators.
            return leader_result.calldata["passes"] == mine["passes"]

        return glvm.run_nondet_unsafe(leader_fn, validator_fn)

    # ---------- write methods ----------

    @gl.public.write
    def create_milestone(self, title: str, criteria: str) -> int:
        clean_title = title.strip()
        if not clean_title or len(clean_title) > 120:
            raise gl.vm.UserError("title must be 1-120 characters")
        lines = self._criteria_list(criteria)
        if not lines or len(lines) > 10:
            raise gl.vm.UserError("criteria must be 1-10 lines, one per line")
        for line in lines:
            if len(line) > 300:
                raise gl.vm.UserError("each criterion must be at most 300 characters")

        milestone_id = self.next_id
        self.milestones[milestone_id] = Milestone(
            id=milestone_id,
            client=gl.message.sender_address,
            freelancer=ZERO_ADDRESS,
            title=clean_title,
            criteria="\n".join(lines),
            deliverable_url="",
            status="open",
            breakdown="[]",
            rationale="",
            criteria_total=u256(len(lines)),
            criteria_passed=u256(0),
        )
        self.next_id = u256(int(milestone_id) + 1)
        return int(milestone_id)

    @gl.public.write
    def submit_deliverable(self, milestone_id: int, deliverable_url: str) -> None:
        milestone = self._get(milestone_id)
        if milestone.status != "open":
            raise gl.vm.UserError("milestone is not open for submissions")
        url = deliverable_url.strip()
        if not (url.startswith("https://") or url.startswith("http://")):
            raise gl.vm.UserError("deliverable_url must be a public http(s) URL")
        if len(url) > 500:
            raise gl.vm.UserError("deliverable_url is too long")
        sender = gl.message.sender_address
        if sender == milestone.client:
            raise gl.vm.UserError("the client cannot submit their own deliverable")
        milestone.freelancer = sender
        milestone.deliverable_url = url
        milestone.status = "submitted"

    @gl.public.write
    def adjudicate(self, milestone_id: int) -> str:
        milestone = self._get(milestone_id)
        if milestone.status != "submitted":
            raise gl.vm.UserError("milestone has no deliverable awaiting adjudication")

        verdict = self._assess(milestone)
        criteria = self._criteria_list(milestone.criteria)
        breakdown = [
            {
                "criterion": criteria[i],
                "pass": verdict["passes"][i],
                "note": verdict["notes"][i],
            }
            for i in range(len(criteria))
        ]
        passed = sum(1 for entry in breakdown if entry["pass"])
        accepted = passed == len(criteria)

        milestone.breakdown = json.dumps(breakdown)
        milestone.rationale = verdict["rationale"]
        milestone.criteria_passed = u256(passed)
        milestone.status = "accepted" if accepted else "rejected"

        rep = self.reputation.get_or_insert_default(milestone.freelancer)
        rep.adjudicated += u256(1)
        if accepted:
            rep.accepted += u256(1)
        rep.criteria_passed += u256(passed)
        rep.criteria_total += u256(len(criteria))
        return milestone.status

    # ---------- view methods ----------

    def _milestone_dict(self, milestone: Milestone) -> dict:
        return {
            "id": int(milestone.id),
            "client": milestone.client.as_hex,
            "freelancer": milestone.freelancer.as_hex,
            "title": milestone.title,
            "criteria": self._criteria_list(milestone.criteria),
            "deliverable_url": milestone.deliverable_url,
            "status": milestone.status,
            "breakdown": json.loads(milestone.breakdown),
            "rationale": milestone.rationale,
            "criteria_total": int(milestone.criteria_total),
            "criteria_passed": int(milestone.criteria_passed),
        }

    @gl.public.view
    def get_milestone(self, milestone_id: int) -> dict:
        return self._milestone_dict(self._get(milestone_id))

    @gl.public.view
    def list_milestones(self) -> list:
        rows = [self._milestone_dict(m) for m in self.milestones.values()]
        rows.sort(key=lambda row: row["id"])
        return rows

    @gl.public.view
    def get_reputation(self, freelancer_address: str) -> dict:
        freelancer = Address(freelancer_address)
        if freelancer not in self.reputation:
            return {
                "freelancer": freelancer.as_hex,
                "adjudicated": 0,
                "accepted": 0,
                "acceptance_rate_bps": 0,
                "criteria_passed": 0,
                "criteria_total": 0,
            }
        rep = self.reputation[freelancer]
        adjudicated = int(rep.adjudicated)
        accepted = int(rep.accepted)
        return {
            "freelancer": freelancer.as_hex,
            "adjudicated": adjudicated,
            "accepted": accepted,
            "acceptance_rate_bps": (accepted * 10000 // adjudicated)
            if adjudicated
            else 0,
            "criteria_passed": int(rep.criteria_passed),
            "criteria_total": int(rep.criteria_total),
        }

    @gl.public.view
    def get_reputation_board(self) -> list:
        board = [self.get_reputation(addr.as_hex) for addr in self.reputation.keys()]
        board.sort(
            key=lambda row: (-row["accepted"], -row["acceptance_rate_bps"])
        )
        return board
