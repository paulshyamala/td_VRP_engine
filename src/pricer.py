"""Monte Carlo fair value of the note at issue.

Pricing date 2026-09-25, AR index starts at the opening level 4,031.74.
Rates come from a curve.Curve (a flat rate is Curve.flat(r)).
Each batch: TR paths (paths.py) -> AR index (index.py) -> monthly levels ->
cash flows (payoff_matrix, same rules as note.payoff) -> discounted to today.
"""
import math

import numpy as np

from curve import Curve
from index import monthly_obs, tr_to_ar
from note import NoteTerms
from paths import simulate_gbm_batches
from schedule import business_day_grid, day_counts, payment_year_fractions, valuation_dates

AR0 = 4031.74


def payoff_matrix(obs, initial_level, terms=NoteTerms(), allow_call=True):
    """Vectorized note.payoff for obs of shape (n_paths, n_obs).

    allow_call=False switches the auto-call off: every path runs to maturity.

    Returns a dict:
      cash_flows: (n_paths, n_obs), coupon + any redemption paid for each observation,
                  zero after a call
      coupon_flows, principal_flows: the same cash flows split into coupons and
                  principal (cash_flows = coupon_flows + principal_flows)
      end_obs: observation the note ended on (1-based)
      called_early: True if called on observations first_call_obs .. n_obs - 1
      coupons_paid: number of coupons paid
      below_barrier_at_maturity: reached maturity with the level below the barrier
      redemption: the principal amount paid back (at the call or at maturity)
    """
    obs = np.asarray(obs, dtype=float)
    n_paths, n_obs = obs.shape
    if n_obs != terms.n_obs:
        raise ValueError(f"obs must have {terms.n_obs} columns, got {n_obs}")

    coupon_level = terms.coupon_barrier * initial_level
    call_level = terms.autocall_barrier * initial_level
    maturity_level = terms.maturity_barrier * initial_level
    coupon = terms.principal * terms.coupon_rate

    coupon_flows = np.zeros((n_paths, n_obs))
    principal_flows = np.zeros((n_paths, n_obs))
    alive = np.ones(n_paths, dtype=bool)
    end_obs = np.zeros(n_paths, dtype=int)
    called_early = np.zeros(n_paths, dtype=bool)
    coupons_paid = np.zeros(n_paths, dtype=int)
    redemption = np.zeros(n_paths)
    below_barrier = np.zeros(n_paths, dtype=bool)

    for i in range(n_obs):
        m = i + 1
        level = obs[:, i]

        # a) Coupon: no memory.
        pays_coupon = alive & (level >= coupon_level)
        coupon_flows[pays_coupon, i] = coupon
        coupons_paid[pays_coupon] += 1

        # b) Autocall: from first_call_obs on, before maturity.
        if allow_call and m >= terms.first_call_obs and m < terms.n_obs:
            called = alive & (level >= call_level)
            principal_flows[called, i] = terms.principal
            redemption[called] = terms.principal
            end_obs[called] = m
            called_early[called] = True
            alive = alive & ~called

        # c) Maturity: the barrier is checked only here.
        if m == terms.n_obs:
            above = alive & (level >= maturity_level)
            below = alive & (level < maturity_level)
            redemption[above] = terms.principal
            ratio = level[below] / initial_level
            redemption[below] = np.maximum(terms.principal * ratio, terms.min_payout)
            principal_flows[alive, i] = redemption[alive]
            end_obs[alive] = m
            below_barrier = below

    return {
        "cash_flows": coupon_flows + principal_flows,
        "coupon_flows": coupon_flows,
        "principal_flows": principal_flows,
        "end_obs": end_obs,
        "called_early": called_early,
        "coupons_paid": coupons_paid,
        "below_barrier_at_maturity": below_barrier,
        "redemption": redemption,
    }


def simulate_obs_batches(curve, sigma, n_paths=100000, seed=42, batch_size=10000,
                         terms=NoteTerms(), ar0=AR0):
    """Yield (obs, n_floored) per batch: AR levels on the 84 valuation dates.

    The paths grow at the risk-free forward rates from the curve (no credit
    spread). price_note and decompose both use this, so with the same seed
    they see exactly the same paths.
    """
    grid = business_day_grid()
    counts = day_counts(grid)
    vdates = valuation_dates(grid)
    n_steps = len(grid) - 1
    t_years = counts.sum() / 365.0              # calendar time from strike to final valuation
    steps_per_year = n_steps / t_years          # so simulate_gbm makes exactly n_steps steps

    # Calendar year fractions of the grid dates, for the drift (interest
    # accrues over weekends; the volatility uses business-day steps).
    grid_times = np.asarray((grid - grid[0]).days, dtype=float) / 365.0

    for tr in simulate_gbm_batches(ar0, None, sigma, t_years, steps_per_year, n_paths,
                                   seed, batch_size, curve=curve, times=grid_times):
        ar, floored = tr_to_ar(tr, counts, ar0=ar0, decrement=terms.decrement_points)
        yield monthly_obs(ar, grid, vdates), floored


def standard_error(values):
    if len(values) < 2:
        return 0.0
    return float(np.std(values, ddof=1) / math.sqrt(len(values)))


def simulate_cash_flows(curve, sigma, n_paths=100000, seed=42, batch_size=10000,
                        terms=NoteTerms(), ar0=AR0, ar_start=None):
    """Undiscounted cash flows for one sigma, kept by batch, and their payment times.

    The credit spread only changes the discounting, not the paths or the cash
    flows, so these can be simulated once and discounted at many spreads
    (discounted_value). Returns (list of (batch_size, n_obs) arrays, t_pay).
    """
    if ar_start is None:
        ar_start = ar0
    batches = []
    for obs, _ in simulate_obs_batches(curve, sigma, n_paths, seed, batch_size, terms, ar_start):
        batches.append(payoff_matrix(obs, ar0, terms)["cash_flows"])
    return batches, payment_year_fractions()


def discounted_value(batches, t_pay, curve, credit_spread):
    """Fair value and SE of simulated cash flows at one credit spread.

    Discounts batch by batch exactly as price_note does, so the result matches it.
    """
    discount = curve.discount_factor(t_pay, credit_spread)
    values = np.concatenate([flows @ discount for flows in batches])
    return float(values.mean()), standard_error(values)


def price_note(r, sigma, credit_spread=0.0, n_paths=100000, seed=42, batch_size=10000,
               terms=NoteTerms(), ar0=AR0, curve=None, allow_call=True, ar_start=None,
               return_path_values=False):
    """Fair value per $100 and note statistics.

    curve: a curve.Curve for the risk-free rates. If None, a flat curve at r.
    allow_call=False prices the note with the auto-call switched off.
    ar_start: where the simulated AR index starts (default ar0). The coupon,
        call and barrier levels always come from ar0, the note's fixed initial
        level: for delta, the index moves but the note's strikes are already set.
    return_path_values=True also returns the discounted value of every path
        ("path_values"), so the SE of a bump difference can be taken path by path.

    The paths grow at the risk-free forward rates because that is the
    risk-neutral drift: a hedger funds the index at the risk-free rate. TD's
    credit risk does not change how the index moves, only how much TD's
    promise to pay is worth today, so the credit spread enters the
    discounting only.
    """
    if curve is None:
        curve = Curve.flat(r)
    if ar_start is None:
        ar_start = ar0

    t_pay = payment_year_fractions()
    discount = curve.discount_factor(t_pay, credit_spread)

    values = []
    end_obs = []
    called_early = []
    coupons_paid = []
    below_barrier = []
    redemption = []
    n_floored = 0
    for obs, floored in simulate_obs_batches(curve, sigma, n_paths, seed, batch_size, terms,
                                             ar_start):
        n_floored += floored
        result = payoff_matrix(obs, ar0, terms, allow_call)   # levels off ar0, not ar_start
        values.append(result["cash_flows"] @ discount)
        end_obs.append(result["end_obs"])
        called_early.append(result["called_early"])
        coupons_paid.append(result["coupons_paid"])
        below_barrier.append(result["below_barrier_at_maturity"])
        redemption.append(result["redemption"])

    values = np.concatenate(values)
    end_obs = np.concatenate(end_obs)
    called_early = np.concatenate(called_early)
    coupons_paid = np.concatenate(coupons_paid)
    below_barrier = np.concatenate(below_barrier)
    redemption = np.concatenate(redemption)
    n = len(values)

    # Call month distribution: obs number -> number of paths called there.
    call_counts = {}
    for m in range(terms.first_call_obs, terms.n_obs):
        call_counts[m] = int(np.sum(called_early & (end_obs == m)))

    # Loss = principal not paid back, only on paths that end below the barrier.
    if below_barrier.any():
        avg_loss_given_loss = float(np.mean(terms.principal - redemption[below_barrier]))
    else:
        avg_loss_given_loss = 0.0

    result = {
        "fair_value": float(values.mean()),
        "se": standard_error(values),
        "n_paths": n,
        "pct_called_early": float(called_early.mean()),
        "call_counts": call_counts,
        "n_matured_above": int(np.sum(~called_early & ~below_barrier)),
        "n_matured_below": int(np.sum(below_barrier)),
        "avg_coupons_paid": float(coupons_paid.mean()),
        "pct_coupons_paid": float(coupons_paid.sum() / end_obs.sum()),
        "pct_below_barrier": float(below_barrier.mean()),
        "avg_loss_given_loss": avg_loss_given_loss,
        "expected_life_years": float(t_pay[end_obs - 1].mean()),
        "n_floored": n_floored,
    }
    if return_path_values:
        result["path_values"] = values
    return result
