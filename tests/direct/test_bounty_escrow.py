"""Direct-mode tests for BountyEscrow.

Run: pytest tests/direct/ -v   (requires genlayer-test + requirements)
Covers: creation + funding, the open multi-hunter race, LLM verdicts
(mocked), single-winner payout, cancel/refund guards, deadline refund
via direct_vm.warp() plus a one-line update of the cached
gl.message_raw["datetime"] (gltest 0.29.2 injects message context once at
deploy and never refreshes its datetime — see _warp_message_time below;
on-chain the host injects a fresh datetime per call, so the update mirrors
production). NOT covered here (Studio integration tests
instead): real GEN movement to EOAs on Studio/Studio Next and
multi-validator consensus on verdicts. Also not asserted here: the
contract's GEN balance view — the direct VM (gltest 0.29) does not
credit message value to the contract balance (its vm source only moves
balances via explicit set_balance / emit_transfer), while on-chain the
host credits payable value before execution. Balance behaviour is
exercised by the Studio integration test instead.
"""

import json
import sys

from tests.direct.conftest import to_hex

ONE_GEN = 10**18
HALF_GEN = 5 * 10**17
DEADLINE_FAR_FUTURE = 4102444800  # 2100-01-01, safely after any test clock
PAST_DEADLINE_ISO = "2100-01-02T00:00:00Z"  # one day past DEADLINE_FAR_FUTURE


def _warp_message_time(direct_vm, iso):
    # Advance the time the contract sees. direct_vm.warp() alone is NOT
    # enough in gltest 0.29.2: it updates vm._datetime and patches
    # datetime.now(), but the contract reads gl.message_raw["datetime"],
    # which the harness injects once at deploy (loader.py, module load)
    # and never refreshes afterwards (vm._refresh_gl_message only updates
    # sender/origin). On-chain the host injects a fresh datetime per call,
    # so updating the cached dict here mirrors production behaviour.
    direct_vm.warp(iso)
    gl = sys.modules.get("genlayer.gl")
    if gl is not None and hasattr(gl, "message_raw"):
        gl.message_raw["datetime"] = iso


def _create(direct_vm, contract, payer, reward=ONE_GEN):
    direct_vm.sender = payer
    direct_vm.value = reward
    return contract.create_bounty(
        "Fix the off-by-one in pagination",
        "The fix lands in main, existing tests pass, and the new test for page 2 passes",
        reward,
        DEADLINE_FAR_FUTURE,
    )


def _setup_verdict_mocks(direct_vm, valid, code):
    direct_vm.mock_web(
        r".*example\.com/fix.*",
        {"status": 200, "body": "PR merged to main. Pagination fixed; page 2 test passes."},
    )
    direct_vm.mock_llm(
        r".*Judge whether the submitted work.*",
        json.dumps({"valid": valid, "code": code}),
    )


def _submit(direct_vm, contract, hunter, url="https://example.com/fix", text="PR link."):
    direct_vm.sender = hunter
    return contract.submit("bounty_0", url, text)


def test_create_bounty_locks_reward(direct_vm, direct_deploy, direct_alice):
    contract = direct_deploy("contracts/bounty_escrow.py")

    bounty_id = _create(direct_vm, contract, direct_alice)

    assert bounty_id == "bounty_0"
    bounty = contract.get_bounty(bounty_id)
    assert bounty["payer"] == to_hex(direct_alice)
    assert bounty["brief"] == "Fix the off-by-one in pagination"
    assert bounty["reward"] == ONE_GEN
    assert bounty["deadline"] == DEADLINE_FAR_FUTURE
    assert bounty["status"] == "open"
    assert bounty["winner"] == ""
    assert bounty["submission_count"] == 0
    assert contract.get_bounty_count() == 1


def test_create_requires_exact_value(direct_vm, direct_deploy, direct_alice):
    contract = direct_deploy("contracts/bounty_escrow.py")
    direct_vm.sender = direct_alice
    direct_vm.value = HALF_GEN
    with direct_vm.expect_revert("Sent value must equal the bounty reward"):
        contract.create_bounty(
            "Fix the off-by-one in pagination",
            "Fix lands in main",
            ONE_GEN,
            DEADLINE_FAR_FUTURE,
        )


def test_create_rejects_past_deadline(direct_vm, direct_deploy, direct_alice):
    contract = direct_deploy("contracts/bounty_escrow.py")
    direct_vm.sender = direct_alice
    direct_vm.value = ONE_GEN
    with direct_vm.expect_revert("Deadline must be in the future"):
        contract.create_bounty(
            "Fix the off-by-one in pagination",
            "Fix lands in main",
            ONE_GEN,
            1,  # 1970-01-01, long past
        )


def test_payer_cannot_submit(direct_vm, direct_deploy, direct_alice):
    contract = direct_deploy("contracts/bounty_escrow.py")
    _create(direct_vm, contract, direct_alice)

    direct_vm.sender = direct_alice
    with direct_vm.expect_revert("Payer cannot submit to their own bounty"):
        contract.submit("bounty_0", "https://example.com/fix", "My own fix.")


def test_open_race_two_hunters_can_submit(
    direct_vm, direct_deploy, direct_alice, direct_bob, direct_charlie
):
    contract = direct_deploy("contracts/bounty_escrow.py")
    _create(direct_vm, contract, direct_alice)

    idx_bob = _submit(direct_vm, contract, direct_bob)
    idx_charlie = _submit(direct_vm, contract, direct_charlie)

    assert idx_bob == 0
    assert idx_charlie == 1
    assert contract.get_bounty("bounty_0")["submission_count"] == 2
    assert contract.get_submission("bounty_0", 0)["hunter"] == to_hex(direct_bob)
    assert contract.get_submission("bounty_0", 1)["hunter"] == to_hex(direct_charlie)
    assert contract.get_submission("bounty_0", 0)["status"] == "pending"


def test_one_pending_submission_per_hunter(
    direct_vm, direct_deploy, direct_alice, direct_bob
):
    contract = direct_deploy("contracts/bounty_escrow.py")
    _create(direct_vm, contract, direct_alice)

    _submit(direct_vm, contract, direct_bob)

    direct_vm.sender = direct_bob
    with direct_vm.expect_revert("You already have a submission awaiting verdict"):
        contract.submit("bounty_0", "https://example.com/fix", "Second attempt.")


def test_verdict_valid_pays_winner_once(
    direct_vm, direct_deploy, direct_alice, direct_bob, direct_charlie
):
    contract = direct_deploy("contracts/bounty_escrow.py")
    _create(direct_vm, contract, direct_alice)
    _submit(direct_vm, contract, direct_bob)
    _submit(direct_vm, contract, direct_charlie)

    _setup_verdict_mocks(direct_vm, True, "valid")
    contract.verify_submission("bounty_0", 0)

    bounty = contract.get_bounty("bounty_0")
    assert bounty["status"] == "won"
    assert bounty["winner"] == to_hex(direct_bob)
    submission = contract.get_submission("bounty_0", 0)
    assert submission["status"] == "valid"
    assert submission["verdict_reason"] == "The submission satisfies the bounty brief."

    # The win is single and final: verifying the other pending submission
    # is refused, so the reward can never be paid twice.
    with direct_vm.expect_revert("Bounty is no longer open"):
        contract.verify_submission("bounty_0", 1)


def test_second_hunter_cannot_submit_after_win(
    direct_vm, direct_deploy, direct_alice, direct_bob, direct_charlie
):
    contract = direct_deploy("contracts/bounty_escrow.py")
    _create(direct_vm, contract, direct_alice)
    _submit(direct_vm, contract, direct_bob)

    _setup_verdict_mocks(direct_vm, True, "valid")
    contract.verify_submission("bounty_0", 0)
    assert contract.get_bounty("bounty_0")["status"] == "won"

    direct_vm.sender = direct_charlie
    with direct_vm.expect_revert("Bounty is no longer open"):
        contract.submit("bounty_0", "https://example.com/fix", "Too late.")


def test_verdict_not_valid_rejects_and_allows_resubmit(
    direct_vm, direct_deploy, direct_alice, direct_bob
):
    contract = direct_deploy("contracts/bounty_escrow.py")
    _create(direct_vm, contract, direct_alice)
    _submit(direct_vm, contract, direct_bob)

    _setup_verdict_mocks(direct_vm, False, "not_valid")
    contract.verify_submission("bounty_0", 0)

    submission = contract.get_submission("bounty_0", 0)
    assert submission["status"] == "rejected"
    assert submission["verdict_reason"] == "The submission does not satisfy the bounty brief."
    # Bounty stays open; the loser gets nothing but may try again.
    assert contract.get_bounty("bounty_0")["status"] == "open"
    assert contract.get_bounty("bounty_0")["winner"] == ""

    idx = _submit(direct_vm, contract, direct_bob, text="Reworked fix.")
    assert idx == 1
    assert contract.get_submission("bounty_0", 1)["status"] == "pending"


def test_verdict_insufficient_rejects(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = direct_deploy("contracts/bounty_escrow.py")
    _create(direct_vm, contract, direct_alice)
    _submit(direct_vm, contract, direct_bob, url="", text="Trust me, it works.")

    _setup_verdict_mocks(direct_vm, False, "insufficient")
    contract.verify_submission("bounty_0", 0)

    submission = contract.get_submission("bounty_0", 0)
    assert submission["status"] == "rejected"
    assert (
        submission["verdict_reason"]
        == "The submission evidence is insufficient to confirm the brief."
    )
    assert contract.get_bounty("bounty_0")["status"] == "open"


def test_verify_requires_pending_submission(
    direct_vm, direct_deploy, direct_alice, direct_bob
):
    contract = direct_deploy("contracts/bounty_escrow.py")
    _create(direct_vm, contract, direct_alice)
    _submit(direct_vm, contract, direct_bob)

    _setup_verdict_mocks(direct_vm, False, "not_valid")
    contract.verify_submission("bounty_0", 0)

    # Already judged — verifying again is refused.
    with direct_vm.expect_revert("Submission is not awaiting verification"):
        contract.verify_submission("bounty_0", 0)


def test_cancel_blocked_while_submission_pending(
    direct_vm, direct_deploy, direct_alice, direct_bob
):
    contract = direct_deploy("contracts/bounty_escrow.py")
    _create(direct_vm, contract, direct_alice)
    _submit(direct_vm, contract, direct_bob)

    # Payer cannot rug a hunter whose submission awaits verdict.
    direct_vm.sender = direct_alice
    with direct_vm.expect_revert("A submission is awaiting verdict — resolve it first"):
        contract.cancel_bounty("bounty_0")

    # Once the submission is judged (rejected), cancel succeeds and refunds.
    _setup_verdict_mocks(direct_vm, False, "not_valid")
    contract.verify_submission("bounty_0", 0)
    direct_vm.sender = direct_alice
    contract.cancel_bounty("bounty_0")
    assert contract.get_bounty("bounty_0")["status"] == "cancelled"


def test_cancel_after_win_blocked(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = direct_deploy("contracts/bounty_escrow.py")
    _create(direct_vm, contract, direct_alice)
    _submit(direct_vm, contract, direct_bob)

    _setup_verdict_mocks(direct_vm, True, "valid")
    contract.verify_submission("bounty_0", 0)

    direct_vm.sender = direct_alice
    with direct_vm.expect_revert("Bounty is no longer open"):
        contract.cancel_bounty("bounty_0")
    assert contract.get_bounty("bounty_0")["winner"] == to_hex(direct_bob)


def test_refund_before_deadline_reverts(direct_vm, direct_deploy, direct_alice):
    contract = direct_deploy("contracts/bounty_escrow.py")
    _create(direct_vm, contract, direct_alice)

    direct_vm.sender = direct_alice
    with direct_vm.expect_revert("Deadline has not passed yet"):
        contract.refund_after_deadline("bounty_0")


def test_refund_after_deadline_no_winner(direct_vm, direct_deploy, direct_alice):
    contract = direct_deploy("contracts/bounty_escrow.py")
    _create(direct_vm, contract, direct_alice)

    # Time-travel the direct VM past the deadline, then refund.
    _warp_message_time(direct_vm, PAST_DEADLINE_ISO)
    direct_vm.sender = direct_alice
    contract.refund_after_deadline("bounty_0")

    assert contract.get_bounty("bounty_0")["status"] == "cancelled"


def test_claim_with_nothing_reverts(direct_vm, direct_deploy, direct_alice):
    contract = direct_deploy("contracts/bounty_escrow.py")
    direct_vm.sender = direct_alice
    with direct_vm.expect_revert("Nothing to claim"):
        contract.claim()


def test_submit_after_deadline_reverts(direct_vm, direct_deploy, direct_alice, direct_bob):
    # Steward feedback 16 Dec 2026: a late submission while the bounty is
    # still open must not be accepted (it would block the payer refund
    # and could take the full reward if verified).
    contract = direct_deploy("contracts/bounty_escrow.py")
    _create(direct_vm, contract, direct_alice)
    _warp_message_time(direct_vm, PAST_DEADLINE_ISO)
    direct_vm.sender = direct_bob
    with direct_vm.expect_revert("Bounty deadline has passed"):
        contract.submit("bounty_0", "https://example.com/fix", "Late PR.")


def test_verify_timely_submission_after_deadline(direct_vm, direct_deploy, direct_alice, direct_bob):
    # A submission made before the deadline may still be verified after it.
    contract = direct_deploy("contracts/bounty_escrow.py")
    _create(direct_vm, contract, direct_alice)
    _submit(direct_vm, contract, direct_bob)
    _setup_verdict_mocks(direct_vm, True, "valid")
    _warp_message_time(direct_vm, PAST_DEADLINE_ISO)
    direct_vm.sender = direct_alice
    contract.verify_submission("bounty_0", 0)
    bounty = contract.get_bounty("bounty_0")
    assert bounty["status"] == "won"
