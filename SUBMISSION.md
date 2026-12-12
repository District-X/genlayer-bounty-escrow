# Submission package — Contribution 2 of 2, week of 8 Dec 2026 (Mon–Sun UTC)

Status: SUBMITTED 12 Dec 2026 — PENDING REVIEW (submission ID 766e7101…,
verified on My Submissions: Builder · Intelligent Contracts, contribution
date 12 Dec 2026, 2 evidence items). Weekly Builder progress 2/2.

Weekly progress: 1/2 submitted (Contribution 1 MilestoneEscrow, ID
cefb81ab…, PENDING REVIEW); this is slot 2/2, week ends Sun 13 Dec 23:59 UTC.

## Form fields (Portal: submit-contribution)

- Category: Intelligent Contracts (0–500 PTS)
- Title: BountyEscrow — LLM-verified open bounty primitive
- Contribution date: 2026-12-12
- Notes (≤1,000 chars — draft below, 595 chars):

BountyEscrow: a reusable GenLayer primitive that locks a GEN reward for a plain-language brief and pays the first hunter whose submitted evidence an LLM verdict — reached by validator consensus — confirms satisfies the acceptance criteria. Open multi-hunter race, single winner, no pre-assigned worker; cancel is blocked while a submission awaits verdict, deadline refunds apply with no winner, and a pull-payment fallback keeps funds from stranding. Contract + direct tests in the repo; deploy on GenLayer Studio (studionet) from the author's own wallet; integration test before production use.

- Evidence items:
  1. GitHub repo — https://github.com/District-X/genlayer-bounty-escrow
  2. GenLayer Explorer contract — https://explorer-studio.genlayer.com/address/0xBaBC8024F533624916971D32B2c8a895A9E9ddcd
     (Form note from Contribution 1, 8 Dec: a raw address under type
     "GenLayer Studio Contract" was REJECTED by the Portal form — that
     type demands a studio.genlayer.com URL. Use the Explorer address URL
     under type "GenLayer Explorer Contract", e.g.
     https://explorer-studio.genlayer.com/address/<contract-address>.)
     Deploy tx: 0x2c726fb887376d2319f66e7e33690c5a39ea8e829068877b1097c75584c9cf26 (ACCEPTED)
     Deployer: 0xE652dB539508F19AE0D2A62aFE66476bA1394cD0 (author's Rabby)

## Steps remaining (in order)

1. [DONE] genvm-lint + pytest tests/direct/ — 16/16 passed (8 Dec 2026).
2. [DONE 12 Dec] Deploy on studionet via CLI --wallet browser, author-signed.
   Address + tx recorded above and in README.
3. [DONE 12 Dec] Repo published: District-X/genlayer-bounty-escrow (public).
4. [DONE 12 Dec] Form submitted with the two evidence items (author did
   reCAPTCHA + Submit; PENDING REVIEW, ID 766e7101…).
5. Record outcome in the builder-contributions ledger.

## Anti-idea-execution compliance

Artifact first: contract + tests + README exist locally before anything is
published. No raw idea has been posted anywhere; the submission evidence
points at the built artifact only.
