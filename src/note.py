"""Payoff of the TD Canada Utilities 200 AR Autocallable Coupon Notes, Series 3686F.

The rules follow rules.md. All amounts are per note (principal = $100).
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class NoteTerms:
    principal: float = 100.0
    n_obs: int = 84                  # monthly valuation dates
    coupon_rate: float = 0.0070      # per month, as a fraction of principal
    coupon_barrier: float = 0.75     # coupon paid if level >= 75% of the opening level
    autocall_barrier: float = 1.05   # called if level >= 105% of the opening level
    first_call_obs: int = 12         # first valuation date where a call can happen
    maturity_barrier: float = 0.75   # principal protected at maturity down to 75%
    min_payout: float = 1.0          # minimum redemption per note
    decrement_points: float = 200.0  # index decrement per year (not used here)


def payoff(path, initial_level, terms=NoteTerms(), allow_call=True):
    """Return the note's cash flows for one path of index closes.

    path: the AR index closing levels on the valuation dates, observation 1..n_obs.
    initial_level: the opening level I0.
    Returns a list of (obs_number, cash_flow) tuples in date order. A month's coupon
    and any principal paid that month are combined into one cash flow. The list
    stops at the call date or at maturity.
    allow_call=False switches the auto-call off, so the note always runs to
    maturity (used to split the price into its parts).
    """
    if len(path) != terms.n_obs:
        raise ValueError(f"path must have {terms.n_obs} levels, got {len(path)}")
    if initial_level <= 0:
        raise ValueError("initial_level must be positive")

    cash_flows = []
    for m in range(1, terms.n_obs + 1):
        level = path[m - 1]

        # Barrier levels in index points. Comparing the level with
        # barrier * initial_level is the same rule as ratio >= barrier,
        # and avoids rounding surprises on a level exactly on the line.
        coupon_level = terms.coupon_barrier * initial_level
        call_level = terms.autocall_barrier * initial_level
        maturity_level = terms.maturity_barrier * initial_level

        # a) Coupon: no memory, a missed month is never paid later.
        coupon = 0.0
        if level >= coupon_level:
            coupon = terms.principal * terms.coupon_rate

        # b) Autocall: from first_call_obs on, before maturity.
        if allow_call and m >= terms.first_call_obs and m < terms.n_obs and level >= call_level:
            cash_flows.append((m, terms.principal + coupon))
            return cash_flows

        # c) Maturity: the 75% principal barrier is checked only here.
        if m == terms.n_obs:
            if level >= maturity_level:
                redemption = terms.principal
            else:
                ratio = level / initial_level
                redemption = max(terms.principal * ratio, terms.min_payout)
            cash_flows.append((m, coupon + redemption))
            return cash_flows

        cash_flows.append((m, coupon))

    return cash_flows


def summarize(cash_flows, terms=NoteTerms()):
    """Total cash, coupons paid, the observation the note ended on, and whether it was called early."""
    coupon = terms.principal * terms.coupon_rate
    total = 0.0
    for _, amount in cash_flows:
        total += amount

    # Every month before the last pays either 0 or exactly one coupon.
    coupons_paid = 0
    for _, amount in cash_flows[:-1]:
        if amount > 0:
            coupons_paid += 1

    # The last month pays coupon + redemption, or redemption only when the
    # level ended below the barrier (no coupon then).
    end_obs, last_amount = cash_flows[-1]
    called_early = end_obs < terms.n_obs
    if called_early or last_amount >= terms.principal + coupon:
        coupons_paid += 1

    return {
        "total": total,
        "coupons_paid": coupons_paid,
        "end_obs": end_obs,
        "called_early": called_early,
    }
