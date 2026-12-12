# BountyEscrow — LLM-verified open bounty (GenLayer Intelligent Contract)

A reusable primitive for paying the first person who actually delivers —
without a human judge and without pre-assigning the work to anyone. The
payer locks GEN against a plain-language brief; any hunter may submit
evidence; an LLM verdict — reached by validator consensus through the
equivalence principle — decides whether the brief is satisfied, and the
contract pays the first valid submission automatically.

## Why this is not another example contract

- It moves real value in an open race: payable creation, `emit_transfer`
  payout to the first valid hunter, and a **pull-payment fallback**
  (`claimable` balances) so funds are never stranded by a failed transfer
  message.
- The judge is the delivery itself: the contract fetches the evidence URL
  and asks the LLM to rule against plain-language criteria — not a vote,
  not a hardcoded source, not a pre-chosen worker.
- The anti-rug rule is part of the design: the payer may cancel and be
  refunded while the bounty is open, but **never while a submission is
  awaiting verdict** — a hunter who submitted in good faith gets their
  verdict first (anyone, including the payer, can trigger it). The same
  guard applies to the deadline refund, so the clock cannot cut off a
  hunter who submitted before the deadline.
- Single-winner semantics: once a submission is judged valid the bounty
  closes — later submissions and further verifications are refused, so
  the reward can never be paid twice.

## How it differs from MilestoneEscrow (sibling primitive)

| | MilestoneEscrow | BountyEscrow |
| --- | --- | --- |
| Work model | One payer + one pre-assigned worker, milestones in sequence | One payer, open race, any number of hunters |
| Reward | Per-milestone amounts, released as each is verified | Single reward, first valid submission takes all |
| Cancel guard | Worker must consent to cancel | No worker to ask — cancel blocked while any submission is pending verdict |
| End states | Paid per milestone / mutual-cancel / deadline refund | Won (single winner) / cancelled / deadline refund |

## How it works

| Step | Method | Who |
| --- | --- | --- |
| Create bounty (locks GEN) | `create_bounty(brief, criteria, reward, deadline)` — payable | payer |
| Submit evidence (URL and/or text) | `submit(bounty_id, evidence_url, evidence_text)` → submission index | any hunter except the payer |
| Verify (LLM verdict, auto-pay on first valid) | `verify_submission(bounty_id, index)` | anyone |
| Cancel + refund (no pending submissions) | `cancel_bounty(bounty_id)` | payer, while open |
| Refund after deadline (no winner, no pending) | `refund_after_deadline(bounty_id)` | payer, after `deadline` |
| Withdraw fallback balance | `claim()` | anyone with claimable GEN |

Views: `get_bounty`, `get_submission`, `get_claimable`, `get_bounty_count`,
`get_contract_balance`. Amounts are GEN in wei (`u256`); deadlines are unix
timestamps. A hunter may hold at most one submission awaiting verdict at a
time; a rejected submission may be followed by a fresh one.

## Validation status (honest)

- [x] Python syntax checked (`py_compile`), 8 Dec 2026.
- [x] `genvm-lint check contracts/bounty_escrow.py` — PASSED (3 checks) +
  validation passed, 11 methods (5 view, 6 write), 8 Dec 2026.
- [x] Direct tests: `pytest tests/direct/ -v` — **16/16 PASSED**
  (genlayer-test 0.29.2, project-local .venv), 8 Dec 2026.
- [ ] Studio integration test + deploy on Studio (chain 61999), then a real
  end-to-end bounty with test GEN.
- [ ] Deploy address recorded here and in the contribution ledger.

Pre-deploy checklist — runtime assumptions taken from verified on-chain/docs
examples, to confirm in the Studio run, not assumed:

1. `gl.message_raw["datetime"]` returns the consensus unix timestamp
   (same source as the on-chain AgentSpaceDebris escrow).
2. `gl.get_contract_at(addr).emit_transfer(value=u256(...))` sends GEN to an
   EOA (docs: Value Transfers).
3. `TreeMap[str, u256].get(key, 0)` default reads behave as in the
   football-bets example (`TreeMap[Address, u256].get(addr, 0)`).
4. `direct_vm.value` funds payable calls in direct mode (genlayer-test docs).

Direct-mode notes (harness limits, not contract bugs):

- The direct VM does not credit message value to the contract balance, so
  balance behaviour is Studio-integration scope (same as MilestoneEscrow).
- gltest 0.29.2 injects `gl.message_raw["datetime"]` once at deploy and
  never refreshes it, so `direct_vm.warp()` alone does not move the time
  the contract sees; the deadline-refund test additionally updates the
  cached `message_raw["datetime"]`, mirroring the per-call injection the
  on-chain host performs (see `_warp_message_time` in the test file).

## Deploy

Via GenLayer CLI from the author's machine, signed by the author's own
wallet — never by an agent key (same route as MilestoneEscrow):

```bash
genlayer deploy --contract bounty_escrow.py --wallet browser
```

Network: studionet (Studio, chain 61999). Constructor takes no arguments.

## Deployment — GenLayer Studio (studionet, chain 61999)

- Contract: `0xBaBC8024F533624916971D32B2c8a895A9E9ddcd`
- Deploy tx: `0x2c726fb887376d2319f66e7e33690c5a39ea8e829068877b1097c75584c9cf26` (ACCEPTED, MAJORITY_AGREE 3 agree / 2 idle)
- Deployer: `0xE652dB539508F19AE0D2A62aFE66476bA1394cD0` (author's own wallet,
  signed in Rabby via `genlayer deploy --wallet browser`)
- Date: 12 December 2026
- Explorer: https://explorer-studio.genlayer.com/address/0xBaBC8024F533624916971D32B2c8a895A9E9ddcd
- Verified after deploy: deployed code byte-identical to
  `contracts/bounty_escrow.py` (15,151 bytes, same SHA-256);
  `get_bounty_count()` and `get_contract_balance()` both return 0.

## License

MIT. Author: Malaka (District-X), December 2026. Built as the second
artifact for the GenLayer Builder 2-contributions/week target — artifact
first, publication as evidence only after it exists (anti-idea-execution
rule).
