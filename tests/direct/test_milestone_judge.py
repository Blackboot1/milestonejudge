"""Direct-mode tests for MilestoneJudge — web + LLM mocked."""

import json

from tests.direct.conftest import to_hex

CRITERIA = "Repository has a README\nContract has direct tests\nFrontend is deployed"


def _mock_assessment(vm, passes):
    vm.mock_web(
        r".*github\.com/Blackboot1/scorecast.*",
        {"status": 200, "body": "ScoreCast README. Direct tests. Live frontend."},
    )
    vm.mock_llm(
        r".*neutral adjudicator.*",
        json.dumps(
            {
                "results": [
                    {"pass": p, "note": "seen in fetched content"} for p in passes
                ],
                "rationale": "Verdict based on the fetched deliverable.",
            }
        ),
    )


def _open_milestone(vm, deploy, client, freelancer):
    contract = deploy("contracts/milestone_judge.py")
    vm.sender = client
    milestone_id = contract.create_milestone("Ship the prediction game", CRITERIA)
    vm.sender = freelancer
    contract.submit_deliverable(
        milestone_id, "https://github.com/Blackboot1/scorecast"
    )
    return contract, milestone_id


def test_all_criteria_pass_accepts_and_builds_reputation(
    direct_vm, direct_deploy, direct_alice, direct_bob
):
    contract, milestone_id = _open_milestone(
        direct_vm, direct_deploy, direct_alice, direct_bob
    )
    _mock_assessment(direct_vm, [True, True, True])
    status = contract.adjudicate(milestone_id)
    assert status == "accepted"

    milestone = contract.get_milestone(milestone_id)
    assert milestone["status"] == "accepted"
    assert milestone["criteria_passed"] == 3
    assert milestone["criteria_total"] == 3
    assert [row["pass"] for row in milestone["breakdown"]] == [True, True, True]
    assert milestone["rationale"]

    rep = contract.get_reputation(to_hex(direct_bob))
    assert rep["adjudicated"] == 1
    assert rep["accepted"] == 1
    assert rep["acceptance_rate_bps"] == 10000
    assert rep["criteria_passed"] == 3


def test_one_failed_criterion_rejects_with_breakdown(
    direct_vm, direct_deploy, direct_alice, direct_bob
):
    contract, milestone_id = _open_milestone(
        direct_vm, direct_deploy, direct_alice, direct_bob
    )
    _mock_assessment(direct_vm, [True, False, True])
    assert contract.adjudicate(milestone_id) == "rejected"

    milestone = contract.get_milestone(milestone_id)
    assert milestone["criteria_passed"] == 2
    assert milestone["breakdown"][1]["pass"] is False
    rep = contract.get_reputation(to_hex(direct_bob))
    assert rep["accepted"] == 0
    assert rep["acceptance_rate_bps"] == 0
    assert rep["criteria_passed"] == 2
    assert rep["criteria_total"] == 3


def test_string_pass_value_is_rejected_not_coerced(
    direct_vm, direct_deploy, direct_alice, direct_bob
):
    # Regression: bool("false") is True, so a string verdict must never be
    # coerced into a pass. The adjudication must fail and record nothing.
    contract, milestone_id = _open_milestone(
        direct_vm, direct_deploy, direct_alice, direct_bob
    )
    _mock_assessment(direct_vm, ["false", True, True])
    with direct_vm.expect_revert("must be a JSON boolean"):
        contract.adjudicate(milestone_id)

    milestone = contract.get_milestone(milestone_id)
    assert milestone["status"] == "submitted"
    assert milestone["criteria_passed"] == 0
    rep = contract.get_reputation(to_hex(direct_bob))
    assert rep["adjudicated"] == 0
    assert rep["accepted"] == 0


def test_reputation_accumulates_across_milestones(
    direct_vm, direct_deploy, direct_alice, direct_bob
):
    contract, first = _open_milestone(
        direct_vm, direct_deploy, direct_alice, direct_bob
    )
    _mock_assessment(direct_vm, [True, True, True])
    contract.adjudicate(first)
    direct_vm.clear_mocks()

    direct_vm.sender = direct_alice
    second = contract.create_milestone("Second job", CRITERIA)
    direct_vm.sender = direct_bob
    contract.submit_deliverable(second, "https://github.com/Blackboot1/scorecast")
    _mock_assessment(direct_vm, [True, True, False])
    contract.adjudicate(second)

    rep = contract.get_reputation(to_hex(direct_bob))
    assert rep["adjudicated"] == 2
    assert rep["accepted"] == 1
    assert rep["acceptance_rate_bps"] == 5000
    board = contract.get_reputation_board()
    assert board[0]["freelancer"] == to_hex(direct_bob)
    assert len(contract.list_milestones()) == 2


def test_client_cannot_submit_own_deliverable(
    direct_vm, direct_deploy, direct_alice
):
    contract = direct_deploy("contracts/milestone_judge.py")
    direct_vm.sender = direct_alice
    milestone_id = contract.create_milestone("Job", CRITERIA)
    with direct_vm.expect_revert("client cannot submit"):
        contract.submit_deliverable(
            milestone_id, "https://github.com/Blackboot1/scorecast"
        )


def test_invalid_inputs_rejected(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = direct_deploy("contracts/milestone_judge.py")
    direct_vm.sender = direct_alice
    with direct_vm.expect_revert("1-120"):
        contract.create_milestone("   ", CRITERIA)
    with direct_vm.expect_revert("1-10 lines"):
        contract.create_milestone("Job", "\n".join(["x"] * 11))
    milestone_id = contract.create_milestone("Job", CRITERIA)
    direct_vm.sender = direct_bob
    with direct_vm.expect_revert("http(s)"):
        contract.submit_deliverable(milestone_id, "ftp://example.com/work")


def test_state_guards(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = direct_deploy("contracts/milestone_judge.py")
    direct_vm.sender = direct_alice
    milestone_id = contract.create_milestone("Job", CRITERIA)
    with direct_vm.expect_revert("no deliverable"):
        contract.adjudicate(milestone_id)
    direct_vm.sender = direct_bob
    contract.submit_deliverable(
        milestone_id, "https://github.com/Blackboot1/scorecast"
    )
    with direct_vm.expect_revert("not open"):
        contract.submit_deliverable(
            milestone_id, "https://github.com/Blackboot1/scorecast"
        )
    _mock_assessment(direct_vm, [True, True, True])
    contract.adjudicate(milestone_id)
    with direct_vm.expect_revert("no deliverable"):
        contract.adjudicate(milestone_id)


def test_unknown_milestone_and_empty_reputation(
    direct_vm, direct_deploy, direct_alice
):
    contract = direct_deploy("contracts/milestone_judge.py")
    direct_vm.sender = direct_alice
    with direct_vm.expect_revert("not found"):
        contract.get_milestone(99)
    rep = contract.get_reputation(to_hex(direct_alice))
    assert rep["adjudicated"] == 0
    assert rep["acceptance_rate_bps"] == 0
    assert contract.list_milestones() == []
