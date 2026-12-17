# Audit: FAKFUN reissue (snapshot accounting + re-entry, token, pool-v3 instance, single-sided)

- Bounty: AIBTC `mxqt7wic65d6d1035745` (11,000 sats, split by severity)
- Repo audited: `Rapha-btc/fakfun-reissue` @ `a34cc8c`
- Method: line-by-line read of all four contracts + templates, scripts and snapshot data;
  dedup against the 17 prior board submissions (read in full before auditing);
  simnet execution (clarinet-sdk) for the single-sided findings; exact integer
  recomputation of holder/quota/LP/presale sums. `verify.py` reproduces the arithmetic below.

## Dedup / credit

The following were first-reported by earlier entries and are **not** re-claimed here:
deploy brick at high re-entry participation (`pool-fakfun > rest`, underflow before
`err u502`), permissionless `fund-rescue` griefing, `MIN_SEED` low-tail brick,
`stx-swapped == stx-paid` exact gate, `swap-stx` router-reported-out trust and missing
slippage floor, refund division-by-zero, single-sided spot-price/sandwich (quote-as-own-max,
0/0 withdraw), `withdraw-remaining-token` accounting, checks-after-effects in deposit,
donation-driven `token-used > initial` underflow, direct-transfer stranding, stuck mints
to `game-wager-v1` / `bob-bonus-faktory`, quota cutoff/netting, `resolve-sells` fee
invention and tx-sender resolution, mixed-currency quota drop, snapshot tip mixing,
`NO_LP_CREDIT` gaps, no-freeze double-dip, rescue-accounting correction (+178,209 sats),
STX fee add-back and aggregator-fee over-credit, Clarinet.toml check-copy deployment,
hardcoded token contract-owner, README release wording. Holder/quota/LP/presale sums and
the pre-hack price were independently recomputed exact (257 holders =
27,848,022,615,559,933; 27 quotas = 57,464,814,856,315,253 units / 6,800,724 sats /
715,735,952 uSTX); no missing post-drain seller was found.

## Findings (new)

### F1 — Medium (B): single-sided allocation is uncapped FCFS; one whale captures the whole subsidy

`contracts/fakfun-single-faktory.clar:67-89`

`deposit-sbtc-for-lp` has only a minimum (`MIN_LP_AMOUNT u20`) and the entry window —
no per-address cap, no per-block cap, no pro-rata, no partial fill. The contract supplies
the FAKFUN leg from the community allocation, so at an honest spot price a depositor who
pays S sats receives LP representing S sats + T FAKFUN (T worth S at spot) and withdraws
60% of it: a claim worth **1.2×S** at unchanged price. The subsidy is therefore worth
capturing in full, immediately, by one address.

Simnet (repo contracts, seeded pool): one deposit of `lp = 28,520,205` (paying
28,520,205 sats) consumed the single-sided allocation from 71,899,875,849,632,144 units
down to 1,314,266,148 units of dust; a minimum deposit (`lp = 20`) afterwards reverts
`err u1`. Every later community member gets nothing. The depositor is barred from
depositing, but an alt wallet is indistinguishable.

This is distinct from the already-reported spot-manipulation/sandwich: it works at a
completely honest price, in the first block.

Fix: cap each address to a share of the allocation (accepting sybil limits), or collect
deposits over the entry window and fill pro-rata / by auction at the end, or partial-fill
with a per-block cap so the allocation cannot be taken in one transaction.

### F2 — Medium (B): depositor is liquid at day ~21 while community deposits lock to day ~90; the remaining allocation can drain the pool's sBTC

`contracts/fakfun-single-faktory.clar:169-195` vs `:113-120`

`withdraw-remaining-token` opens at `creation + ENTRY_PERIOD` (3,024 burn blocks) with no
vesting, while depositors cannot withdraw until `creation + LOCK_PERIOD` (12,960). The
remaining allocation is structurally large relative to the pool's token reserve (it is
everything nobody matched), so selling even a fraction of it into the pool extracts most
of the pool's sBTC — which is the re-entry/rescue money. Fraction of pool sBTC drained by
selling R FAKFUN against token reserve Rt is `0.997R / (Rt + 0.997R)`: at
remaining = 10× pool token reserve, selling 10% of the remainder drains ~49.9% of pool
sBTC; selling all of it drains ~90.9% (see `verify.py`).

Simnet (100k-sat seed scenario): the depositor withdrew 71,874,607,712,798,345 units of
remaining FAKFUN and selling only 10% of it extracted 105,817 of 110,023 sats of pool
sBTC reserve (**96.2%**), while a community depositor's withdraw still reverted
`err u407` (still locked).

Distinct from the reported `withdraw-remaining-token` accounting bug (repeatable sweep):
this is the first, legitimate withdrawal and its liquidity asymmetry.

Fix: vest the remaining allocation until the community unlock (or release in tranches
matched to it), so the provider cannot exit into the pool ahead of locked depositors.

### F3 — Low-Medium (B): shared unlock makes late entry a free look

`contracts/fakfun-single-faktory.clar:26-27,85,101,113`

All deposits unlock at `creation + 12,960` although entry stays open 3,024 blocks. A
first-block depositor is locked 12,960 burn blocks; a last-block depositor 9,937 —
**23.3% shorter** — for the identical exit. Rational depositors wait ~21 days, observe
price and pool health, and deposit only if the subsidy is still attractive; early
depositors bear more risk for the same claim (adverse selection against the pool's
early liquidity). Simnet-verified: both withdraw in the same block.

Fix: per-deposit unlock (`deposit-block + LOCK_PERIOD`), or shorten the entry window.

### F4 — Medium (B, liveness): re-entry OWNER is immutable and single-key; payers have no early exit

`contracts/fakfun-reentry-faktory.clar:19,106-108,135-141,156,192`

`OWNER = tx-sender` at deploy, with no rotation or backup. `swap-stx` is owner-only and
`release-to-pool` requires `tx-sender == OWNER` and `contract-caller == .fakfun-faktory-v2`
(relative to OWNER), so the token deploy must also come from the same key. If that key is
lost or stalls after sellers have paid, STX can never be swapped, release fails
`ERR_STX_LEFT`, and every payer plus the rescue funder is locked until `REFUND_AFTER`
(deadline + 4,320 burn blocks, ~40 days from deploy) — `refund`/`refund-rescue` have no
earlier path even if the owner demonstrably never acts. Relatedly, the hardcoded Jing
router (`:113-114`) is the only swap path: if it is paused/broken during
`[DEADLINE, REFUND_AFTER)`, the same total failure follows, with no partial
sats-only release.

Distinct from the reported hardcoded token `contract-owner` (metadata only): this key
gates all the money.

Fix: two-step owner rotation / backup owner; or make `swap-stx` permissionless after a
grace period with an on-chain price floor; or allow early refunds if no swap progress by
a stated block. Allowlist a fallback router or a partial release that refunds STX
pro-rata.

### F5 — Low-Medium (B): re-entry is all-or-nothing, exact-amount, self-only — the two largest quotas are multisigs

`contracts/fakfun-reentry-faktory.clar:70-89`

`reenter` requires `tx-sender == quota holder`, the exact full amount, once. The two
largest quotas are multisig principals (`SMAQBT70…` 4,056,030 sats /
15,561,005,070,368,300 units at `:229`; `SMH8FRN3…` 463,144 sats /
7,175,194,183,755,055 units at `:231`). If a multisig cannot assemble signers or full
funds inside 1,440 burn blocks, the quota is lost entirely; `fund-rescue` cannot help
because it credits no quota. There is no pay-on-behalf (which is safe — the payer is
gifting) and no partial/proportional re-entry. Refunds are likewise self-only.

Fix: `reenter-for(who)` crediting `who` while `tx-sender` pays; optionally partial
payments minting proportionally.

### F6 — Low (B): 60/40 rounding systematically short-changes small depositors; `USER_BPS` is a percent

`contracts/fakfun-single-faktory.clar:29,115-116`

`out = floor(user-lp * 60 / 100)`, burn takes the remainder: lp=21 → 57.1% out, lp=22 →
59.1%, lp=23 → 56.5%, lp=24 → 58.3%; only multiples of 5 get exactly 60% (simnet-verified
lp=23 → out 13, burn 10). Combined with ceil-on-deposit / floor-on-remove, dust always
flows to pool/burn. `USER_BPS u60` is a percent (denominator 100); an integrator reading
it as basis points is off by 100×.

Fix: require lp multiples of 5 (or carry the remainder), rename to `USER_PCT`.

### F7 — Low (A/B, procedural): regeneration pipeline can silently go stale; no cross-validation

`README.md:180-184,204`, `scripts/gen-token.mjs:15,36`, `scripts/gen-reentry.mjs:6-16`,
`scripts/export-accounts.mjs:7-24`

The README verify sequence runs pre-seats → snapshot → resolve-sells → gen-token →
export-accounts **without gen-reentry**, and line 204 says gen-token reads
`reentry.json` (it reads `sells-resolved.json` and writes `reentry.json`). No script
cross-validates: gen-token does not check `meta.eligibleSum`/count/duplicates/hackers in
holder rows; gen-reentry does not check duplicates or `fakfun > 0`; `load` in the
re-entry contract (`fakfun-reentry-faktory.clar:64-66`) does a bare `map-insert` and
discards the result, so a duplicated `who` in a regenerated quota list is silently
dropped, and a quota with both `sats > 0` and `ustx > 0` would pay only the STX leg
(`:79-83`) while a `sats = ustx = 0` quota bricks on a u0 transfer. A partial rerun at
final-snapshot time can therefore make `accounts.json` ≠ deployed quotas, or drop a paid
seller from the token list (→ `err u501` brick) with no alarm. Current generated files
are byte-identical reconstructions and internally consistent — this is a final-run
footgun, not a wrong number today.

Fix: one documented regeneration order including gen-reentry before export; freeze/hash
inputs once quotas deploy; assert totals/count/duplicates/excluded across all three
scripts; assert quota shape (`fakfun > 0`, xor(sats, ustx)) in `load` and check the
`map-insert` result.

### F8 — Low/Info (B): pool admin is permanent; minimum fee distorts small trades

`contracts/fakfun-faktory-pool-v3.clar:6,87-93,363-365,387-424` and `:16,281-291`

`DEPLOYER` can forever `approve-caller` arbitrary contracts (bypassing the buy/sell gate
for atomic contract strategies), `set-gated`, and `set-token-uri`; initialize also
pre-approves `fakfun-core-v3`. The admin cannot drain/mint/change reserves, and wallets
can already trade, so impact is bounded. Separately the fee `ceil(amount*1000/1e6)` has a
1-sat floor: a 2-sat buy pays 50% fee, a 10-sat buy 10% (upstream-identical code).
Fix: renounce/timelock admin after setup; document or enforce a minimum trade size.

## Checked clean (beyond prior entries)

- Double-claim: `paid`/`refunded` insert-before-transfer, `released` flag, initialize
  guards (`contract-caller == token` + opened flags); failures roll back atomically.
- Time windows: reenter/fund-rescue `< DEADLINE`; swap/release `[DEADLINE, REFUND_AFTER)`;
  refund `>= REFUND_AFTER`; consistently `burn-block-height`, no boundary race.
- Mint only in the token deploy block; `MAX` cap in `define-fungible-token`; asserts
  u500/u501/u503; holder∩quota overlap is one principal by design (residual balance +
  buy-back), excluded ∩ all buckets = 0.
- `fakfun-for-sats` floors; remainder < 1 sat-equivalent falls to single-sided.
- Trait substitution rejected everywhere (`contract-of token == ROCK`, pool
  `check-token`); old FAKFUN cannot be substituted. `as-contract?` allowances are exact
  per leg, so the token's `tx-sender == sender` transfer check does not brick pool/single.
- Pool diff vs upstream `Rapha-btc/faktory-pool-v3`: only the custom `initialize-pool`
  (no fund pull / asset proof, seed LP to burn, approves `fakfun-core-v3`); trade math
  identical. In this deploy flow the missing balance proof is not exploitable (mint +
  release are exact and atomic in the same transaction) — an assert of actual balances
  at initialize would still be cheap defense-in-depth.
- First-depositor/donation: seed LP all to burn, supply ≥ `MIN_SEED` forever; reserves
  are internal vars so donations do not move price (stranding already reported).
  Add-ceil/remove-floor/fee-ceil are pool-favored; add-remove roundtrip cannot profit.
  Zero-out trades revert (simnet: buy 1 sat `err u3`, sell 1,000,000 units `err u1`).
- LP accounting exact: map credit = lp amount, `out + burn = user-lp`,
  `total-lp-tokens = Σ map`, delete-before-remove in withdraw.
- Generated files reconstruct byte-identically (token 30,092 B, re-entry 13,616 B);
  decimals/name/symbol/URI match the reference token; presale 20 seats exact.
