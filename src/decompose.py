"""Split the note's fair value into its pieces, all on ONE set of paths.

    value = bond + coupons_nocall - put_nocall + autocall
    autocall = lost_coupons + early_principal + avoided_losses

bond            100 paid at maturity, discounted (same on every path)
coupons_nocall  coupons if the note could never be called
put_nocall      principal lost at maturity below 75%, if never called (shown positive)
lost_coupons    coupons not received because the note was called (negative)
early_principal on called paths: $100 at the call date instead of $100 at maturity
avoided_losses  on called paths: the maturity loss they would have taken without the call

Every piece is an average of per-path values, so each has a standard error.
All cash flows are discounted with curve.discount_factor(t, credit_spread).
"""
import numpy as np

from note import NoteTerms
from pricer import AR0, payoff_matrix, simulate_obs_batches, standard_error
from schedule import payment_year_fractions

PIECES = ["bond", "coupons_nocall", "put_nocall", "value_nocall",
          "lost_coupons", "early_principal", "avoided_losses", "autocall", "value", "fee"]


def decompose(curve, sigma, credit_spread, n_paths=100000, seed=42, batch_size=10000,
              terms=NoteTerms(), ar0=AR0):
    """Return {piece: (mean, se)} plus 'sum_error' (pieces vs value) and 'n_paths'."""
    t_pay = payment_year_fractions()
    df = curve.discount_factor(t_pay, credit_spread)
    df_maturity = df[-1]

    per_path = {name: [] for name in PIECES}
    for obs, _ in simulate_obs_batches(curve, sigma, n_paths, seed, batch_size, terms, ar0):
        call = payoff_matrix(obs, ar0, terms, allow_call=True)
        nocall = payoff_matrix(obs, ar0, terms, allow_call=False)
        n = obs.shape[0]

        bond = np.full(n, terms.principal * df_maturity)
        coupons_nocall = nocall["coupon_flows"] @ df
        loss_nocall = terms.principal - nocall["redemption"]          # 0 unless below 75%
        put_nocall = np.where(nocall["below_barrier_at_maturity"], loss_nocall * df_maturity, 0.0)
        value_nocall = bond + coupons_nocall - put_nocall

        value = call["cash_flows"] @ df
        called = call["called_early"]
        lost_coupons = call["coupon_flows"] @ df - coupons_nocall
        # $100 at the call payment date instead of $100 at maturity.
        call_payment_df = df[call["end_obs"] - 1]
        early_principal = np.where(called, terms.principal * (call_payment_df - df_maturity), 0.0)
        # Losses with the call happen only on paths that are never called, so the
        # avoided part is the no-call loss on the paths that do get called.
        put_call = np.where(call["below_barrier_at_maturity"], loss_nocall * df_maturity, 0.0)
        avoided_losses = put_nocall - put_call
        autocall = value - value_nocall

        for name, values in [("bond", bond), ("coupons_nocall", coupons_nocall),
                             ("put_nocall", put_nocall), ("value_nocall", value_nocall),
                             ("lost_coupons", lost_coupons), ("early_principal", early_principal),
                             ("avoided_losses", avoided_losses), ("autocall", autocall),
                             ("value", value), ("fee", terms.principal - value)]:
            per_path[name].append(values)

    result = {}
    for name in PIECES:
        values = np.concatenate(per_path[name])
        result[name] = (float(values.mean()), standard_error(values))

    def mean(name):
        return result[name][0]

    pieces_sum = mean("bond") + mean("coupons_nocall") - mean("put_nocall") + mean("autocall")
    autocall_sum = mean("lost_coupons") + mean("early_principal") + mean("avoided_losses")
    result["sum_error"] = abs(pieces_sum - mean("value"))
    result["autocall_sum_error"] = abs(autocall_sum - mean("autocall"))
    result["n_paths"] = len(np.concatenate(per_path["value"]))
    return result
