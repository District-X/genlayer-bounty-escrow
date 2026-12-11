# Submission package — Contribution 2 of 2, week of 8 Dec 2026 (Mon–Sun UTC)

Status: LOCAL BUILD ONLY — lint + tests green; NOT deployed, NOT published,
NOT submitted. Deploy (author-signed via CLI `--wallet browser`), repo
publish, and Portal form submission are the author's later steps.

Weekly progress: 1/2 submitted (Contribution 1 MilestoneEscrow, ID
cefb81ab…, PENDING REVIEW); this is slot 2/2, week ends Sun 13 Dec 23:59 UTC.

## Form fields (Portal: submit-contribution)

- Category: Intelligent Contracts (0–500 PTS)
- Title: BountyEscrow — LLM-verified open bounty primitive
- Contribution date: _to fill on deploy_
- Notes (≤1,000 chars — draft below, 595 chars):

BountyEscrow: a reusable GenLayer primitive that locks a GEN reward for a plain-language brief and pays the first hunter whose submitted evidence an LLM verdict — reached by validator consensus — confirms satisfies the acceptance criteria. Open multi-hunter race, single winner, no pre-assigned worker; cancel is blocked while a submission awaits verdict, deadline refunds apply with no winner, and a pull-payment fallback keeps funds from stranding. Contract + direct tests in the repo; deploy on GenLayer Studio (studionet) from the author's own wallet; integration test before production use.

- Evidence items:
  1. GitHub repo — _to fill after publish_
  2. GenLayer Explorer contract — _to fill after deploy_
     (Form note from Contribution 1, 8 Dec: a raw address under type
     "GenLayer Studio Contract" was REJECTED by the Portal form — that
     type demands a studio.genlayer.com URL. Use the Explorer address URL
     under type "GenLayer Explorer Contract", e.g.
     https://explorer-studio.genlayer.com/address/<contract-address>.)
     Deploy tx: _to fill after deploy_
     Deployer: 0xE652dB539508F19AE0D2A62aFE66476bA1394cD0 (author's Rabby)

## Steps remaining (in order)

1. [DONE] genvm-lint + pytest tests/direct/ — 16/16 passed (8 Dec 2026).
2. [ ] Deploy on studionet via CLI --wallet browser, author-signed.
   Address + tx recorded above and in README.
3. [ ] Repo published: District-X/genlayer-bounty-escrow (public).
4. Submit the form above with the two evidence items (needs the user's
   logged-in Portal session + reCAPTCHA).
5. Record outcome in the builder-contributions ledger.

## Anti-idea-execution compliance

Artifact first: contract + tests + README exist locally before anything is
published. No raw idea has been posted anywhere; the submission evidence
points at the built artifact only.
