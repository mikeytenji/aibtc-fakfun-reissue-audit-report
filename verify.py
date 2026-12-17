#!/usr/bin/env python3
"""Arithmetic checks for the FAKFUN reissue audit (repo a34cc8c). No repo code executed."""
# F1: single-sided subsidy at honest spot price.
# Deposit S sats pairs T FAKFUN from the contract at spot (T worth S sats at spot).
# LP minted represents S sats + T token; withdraw removes 60% -> 0.6S sats + 0.6T token,
# worth 1.2S at unchanged spot. The 40% burnt stays in pool.
for S in (20, 100_000, 28_520_205):
    print(f"deposit {S} sats -> 60% LP claim worth {S*120//100} sats at spot (subsidy {S*20//100})")

# F2: depositor remaining dump fraction of pool sBTC reserve.
# Sell R token into pool with token reserve Rt, sBTC reserve Rs (0.3% fee approx 0.997):
# sBTC out = Rs * 0.997R / (Rt + 0.997R)
def drain_frac(R, Rt):
    return 0.997 * R / (Rt + 0.997 * R)
for ratio in (1, 5, 10, 25):
    print(f"remaining/pool-token-reserve = {ratio}x -> selling 10% of remaining drains "
          f"{drain_frac(0.1*ratio, 1.0)*100:.1f}% of pool sBTC; selling all drains {drain_frac(ratio,1.0)*100:.1f}%")

# F3: shared unlock
print("early depositor lock: 12960 burn blocks; last-block depositor lock:", 12960-3023,
      f"({(12960-(12960-3023))/12960*100:.1f}% shorter)")

# F6: 60/40 rounding
for lp in range(20, 31):
    out = lp * 60 // 100
    print(f"lp={lp} out={out} ({out/lp*100:.1f}%) burn={lp-out}")

# Checked-clean sums from generated contracts
holders = 27848022615559933
quotas = 57464814856315253
print("holders+quotas =", holders + quotas, "< MAX 100000000000000000:", holders + quotas < 10**17)
