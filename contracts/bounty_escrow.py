# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

# BountyEscrow — an LLM-verified open bounty primitive for GenLayer.
#
# Problem: a payer who wants a small, well-defined job done (fix a bug, write
# a snippet, produce a design, research a question) has no trustless way to
# offer the reward to *anyone* and pay only the first hunter who actually
# delivers. Traditional bounties need a human judge to read every submission;
# GenLayer's Internet Court judges whole disputes, but there is no small
# reusable primitive that turns an open call for work into a race decided by
# an LLM verdict on the submitted evidence itself.
#
# This contract is that primitive:
#   1. A payer locks GEN as the reward for one plain-language brief with
#      acceptance criteria and a deadline.
#   2. Any hunter (anyone except the payer) may submit evidence (URL and/or
#      text). There is no pre-assigned worker and no limit on the number of
#      hunters; each hunter may hold at most one submission awaiting verdict
#      at a time.
#   3. Anyone can trigger verification of a submission: the contract fetches
#      the evidence URL, an LLM judges it against the criteria, and
#      validators reach consensus through the equivalence principle. The
#      FIRST submission judged valid wins the whole reward automatically;
#      every other submission — pending or later — is then closed out.
#      A rejected submission costs the hunter nothing and the hunter may
#      resubmit; the bounty stays open until someone wins or it ends.
#   4. Safety valves: the payer may cancel and be refunded while the bounty
#      is open, but never while a submission is awaiting verdict (a hunter
#      who submitted in good faith must get their verdict first); after the
#      deadline with no winner the payer may reclaim the reward; and a
#      pull-payment fallback (claimable balances) applies if a push transfer
#      ever fails, so funds can never be stranded by a failed message.
#
# How this differs from MilestoneEscrow (the sibling primitive):
#   - One brief, one reward, open race — no payer/worker pair, no per-
#     milestone schedule, no worker consent step.
#   - Single-winner semantics: the first valid submission ends the bounty;
#     losers get nothing and late submissions are refused outright.
#   - Cancel is guarded by pending submissions instead of by worker consent,
#     because there is no single worker to ask.
#
# Value is GEN (wei, 1 GEN = 10^18 wei). Amounts use u256 throughout.
# Network target: GenLayer Studio Next (chain 61997) / Studio (61999).
# Author: Malaka (District-X) — second Builder contribution, Dec 2026.

import json
from datetime import datetime

from dataclasses import dataclass
from genlayer import *


@allow_storage
@dataclass
class Bounty:
    id: str
    payer: Address
    brief: str
    criteria: str
    reward: u256
    deadline: u256  # unix timestamp; payer may refund after this time
    status: str  # open | won | cancelled
    winner: str  # hex address of the winning hunter, "" while no winner
    submission_count: u256


@allow_storage
@dataclass
class Submission:
    hunter: Address
    evidence_url: str
    evidence_text: str
    status: str  # pending | valid | rejected
    verdict_reason: str


class BountyEscrow(gl.Contract):
    bounties: TreeMap[str, Bounty]
    submissions: TreeMap[str, Submission]
    claimable: TreeMap[str, u256]
    bounty_count: u256

    def __init__(self):
        self.bounty_count = 0

    # -- internal helpers -------------------------------------------------

    def _now(self) -> int:
        # Trusted timestamp from consensus context (same source as the
        # on-chain AgentSpaceDebris escrow example: gl.message_raw['datetime']).
        # The value arrives as an ISO-8601 string on current runtimes and as
        # epoch seconds on others; accept both.
        raw = gl.message_raw["datetime"]
        if isinstance(raw, (int, float)):
            return int(raw)
        return int(datetime.fromisoformat(str(raw)).timestamp())

    def _submission_key(self, bounty_id: str, index: int) -> str:
        return f"{bounty_id}:{index}"

    def _get_bounty(self, bounty_id: str) -> Bounty:
        if bounty_id not in self.bounties:
            raise gl.vm.UserError("Bounty not found")
        return self.bounties[bounty_id]

    def _get_submission(self, bounty_id: str, index: int) -> Submission:
        key = self._submission_key(bounty_id, index)
        if key not in self.submissions:
            raise gl.vm.UserError("Submission not found")
        return self.submissions[key]

    def _has_pending_submission(self, bounty: Bounty) -> bool:
        # True if any submission of this bounty still awaits a verdict.
        for i in range(int(bounty.submission_count)):
            if self.submissions[self._submission_key(bounty.id, i)].status == "pending":
                return True
        return False

    def _pay(self, recipient: Address, amount: u256) -> None:
        # Push payment with pull-payment fallback: if the transfer message
        # fails, the amount becomes claimable instead of being lost.
        if amount <= 0:
            return
        try:
            gl.get_contract_at(recipient).emit_transfer(value=u256(int(amount)))
        except Exception:
            key = recipient.as_hex
            self.claimable[key] = self.claimable.get(key, 0) + amount

    def _judge_submission(
        self, brief: str, criteria: str, evidence_url: str, evidence_text: str
    ) -> dict:
        def judge() -> str:
            if evidence_url == "":
                web_data = "(no URL provided)"
            else:
                web_data = gl.nondet.web.render(evidence_url, mode="text")

            task = f"""
Judge whether the submitted work satisfies the bounty brief.

Bounty brief: {brief}

Acceptance criteria:
{criteria}

Evidence URL content:
{web_data}

Evidence text submitted by the hunter:
{evidence_text}

Respond in JSON:
{{
    "valid": bool, // true only if the evidence clearly shows the brief is satisfied
    "code": str // exactly one of: "valid" (brief clearly satisfied), "not_valid" (evidence shows the brief is not satisfied), "insufficient" (evidence is missing, unreachable, or too thin to judge). Use "valid" if and only if valid is true.
}}

It is mandatory that you respond only using the JSON format above,
nothing else. Don't include any other words or characters,
your output must be only JSON without any formatting prefix or suffix.
This result should be perfectly parsable by a JSON parser without errors.
        """

            result = gl.nondet.exec_prompt(task, response_format="json")
            return json.dumps(result, sort_keys=True)

        result_json = json.loads(gl.eq_principle.strict_eq(judge))
        return result_json

    # -- bounty lifecycle -------------------------------------------------

    @gl.public.write.payable
    def create_bounty(
        self, brief: str, criteria: str, reward: u256, deadline: u256
    ) -> str:
        # Creates the bounty and locks the reward. The GEN sent with this
        # call must equal the reward exactly.
        if gl.message.value != reward:
            raise gl.vm.UserError("Sent value must equal the bounty reward")
        if reward <= 0:
            raise gl.vm.UserError("Bounty reward must be positive")
        if deadline <= self._now():
            raise gl.vm.UserError("Deadline must be in the future")

        bounty_id = f"bounty_{self.bounty_count}"
        self.bounty_count += 1

        self.bounties[bounty_id] = Bounty(
            id=bounty_id,
            payer=gl.message.sender_address,
            brief=brief,
            criteria=criteria,
            reward=reward,
            deadline=deadline,
            status="open",
            winner="",
            submission_count=0,
        )
        return bounty_id

    @gl.public.write
    def submit(
        self, bounty_id: str, evidence_url: str, evidence_text: str
    ) -> int:
        # Open race: anyone except the payer may submit. A hunter may hold
        # at most one submission awaiting verdict at a time; a rejected
        # submission may be followed by a fresh one. Returns the submission
        # index so the hunter (or anyone) can trigger verification.
        bounty = self._get_bounty(bounty_id)
        if bounty.status != "open":
            raise gl.vm.UserError("Bounty is no longer open")
        if self._now() > int(bounty.deadline):
            raise gl.vm.UserError("Bounty deadline has passed")
        if gl.message.sender_address == bounty.payer:
            raise gl.vm.UserError("Payer cannot submit to their own bounty")
        if evidence_url == "" and evidence_text == "":
            raise gl.vm.UserError("Provide an evidence URL, evidence text, or both")
        for i in range(int(bounty.submission_count)):
            existing = self.submissions[self._submission_key(bounty_id, i)]
            if (
                existing.hunter == gl.message.sender_address
                and existing.status == "pending"
            ):
                raise gl.vm.UserError("You already have a submission awaiting verdict")

        index = int(bounty.submission_count)
        self.submissions[self._submission_key(bounty_id, index)] = Submission(
            hunter=gl.message.sender_address,
            evidence_url=evidence_url,
            evidence_text=evidence_text,
            status="pending",
            verdict_reason="",
        )
        bounty.submission_count += 1
        return index

    @gl.public.write
    def verify_submission(self, bounty_id: str, index: int) -> None:
        # Anyone may trigger verification. The LLM verdict is reached by
        # validator consensus (equivalence principle). The first submission
        # judged valid wins the whole reward in the same call and closes the
        # bounty; any other submission is then refused outright. A rejected
        # submission leaves the bounty open and its hunter may resubmit.
        bounty = self._get_bounty(bounty_id)
        if bounty.status != "open":
            raise gl.vm.UserError("Bounty is no longer open")
        submission = self._get_submission(bounty_id, index)
        if submission.status != "pending":
            raise gl.vm.UserError("Submission is not awaiting verification")

        verdict = self._judge_submission(
            bounty.brief,
            bounty.criteria,
            submission.evidence_url,
            submission.evidence_text,
        )
        # The consensus payload is deliberately small and enumerable
        # (valid + a fixed verdict code) so strict equality can hold across
        # validators; the stored reason is mapped deterministically here.
        code = str(verdict.get("code", ""))
        if code not in ("valid", "not_valid", "insufficient"):
            code = "valid" if verdict.get("valid") is True else "not_valid"
        submission.verdict_reason = {
            "valid": "The submission satisfies the bounty brief.",
            "not_valid": "The submission does not satisfy the bounty brief.",
            "insufficient": "The submission evidence is insufficient to confirm the brief.",
        }[code]

        if verdict.get("valid") is True:
            submission.status = "valid"
            bounty.status = "won"
            bounty.winner = submission.hunter.as_hex
            self._pay(submission.hunter, bounty.reward)
        else:
            submission.status = "rejected"

    @gl.public.write
    def cancel_bounty(self, bounty_id: str) -> None:
        # Payer-only. Refunds the reward while the bounty is open — but
        # never while a submission is awaiting verdict: a hunter who
        # submitted in good faith must get their verdict first (anyone,
        # including the payer, can trigger it). Already-won bounties cannot
        # be cancelled; the winner keeps the reward.
        bounty = self._get_bounty(bounty_id)
        if bounty.status != "open":
            raise gl.vm.UserError("Bounty is no longer open")
        if gl.message.sender_address != bounty.payer:
            raise gl.vm.UserError("Only the payer can cancel the bounty")
        if self._has_pending_submission(bounty):
            raise gl.vm.UserError("A submission is awaiting verdict — resolve it first")

        bounty.status = "cancelled"
        self._pay(bounty.payer, bounty.reward)

    @gl.public.write
    def refund_after_deadline(self, bounty_id: str) -> None:
        # Payer-only. Once the deadline has passed with no winner, the payer
        # may reclaim the reward. A pending submission still blocks the
        # refund until it is judged, so a hunter who submitted before the
        # deadline cannot be cut off by the clock.
        bounty = self._get_bounty(bounty_id)
        if bounty.status != "open":
            raise gl.vm.UserError("Bounty is no longer open")
        if gl.message.sender_address != bounty.payer:
            raise gl.vm.UserError("Only the payer can refund after the deadline")
        if self._now() <= int(bounty.deadline):
            raise gl.vm.UserError("Deadline has not passed yet")
        if self._has_pending_submission(bounty):
            raise gl.vm.UserError("A submission is awaiting verdict — resolve it first")

        bounty.status = "cancelled"
        self._pay(bounty.payer, bounty.reward)

    @gl.public.write
    def claim(self) -> None:
        # Pull-payment: withdraw GEN that fell back to claimable when a push
        # transfer failed.
        sender = gl.message.sender_address
        key = sender.as_hex
        amount = self.claimable.get(key, 0)
        if amount <= 0:
            raise gl.vm.UserError("Nothing to claim")
        self.claimable[key] = 0
        gl.get_contract_at(sender).emit_transfer(value=u256(int(amount)))

    # -- views ------------------------------------------------------------

    @gl.public.view
    def get_bounty(self, bounty_id: str) -> dict:
        bounty = self._get_bounty(bounty_id)
        return {
            "id": bounty.id,
            "payer": bounty.payer.as_hex,
            "brief": bounty.brief,
            "criteria": bounty.criteria,
            "reward": int(bounty.reward),
            "deadline": int(bounty.deadline),
            "status": bounty.status,
            "winner": bounty.winner,
            "submission_count": int(bounty.submission_count),
        }

    @gl.public.view
    def get_submission(self, bounty_id: str, index: int) -> dict:
        submission = self._get_submission(bounty_id, index)
        return {
            "hunter": submission.hunter.as_hex,
            "evidence_url": submission.evidence_url,
            "evidence_text": submission.evidence_text,
            "status": submission.status,
            "verdict_reason": submission.verdict_reason,
        }

    @gl.public.view
    def get_claimable(self, account: str) -> int:
        return int(self.claimable.get(Address(account).as_hex, 0))

    @gl.public.view
    def get_bounty_count(self) -> int:
        return int(self.bounty_count)

    @gl.public.view
    def get_contract_balance(self) -> int:
        return int(self.balance)
