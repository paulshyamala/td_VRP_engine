"""Find the volatility at which the model price equals a target (e.g. TD's $96.34)."""
from scipy.optimize import brentq

from pricer import price_note

SIGMA_LOW = 0.05
SIGMA_HIGH = 0.30
PRICE_TOLERANCE = 0.01      # dollars per $100


def implied_sigma(target, curve, credit_spread, n_paths=100000, seed=42, batch_size=10000,
                  verbose=True):
    """Return (sigma, price at that sigma, number of price evaluations).

    Every evaluation uses the same seed (common random numbers), so the price
    is a smooth, decreasing function of sigma and the root finder is not
    chasing Monte Carlo noise.
    """
    evaluations = []

    def price_gap(sigma):
        price = price_note(None, sigma, credit_spread, n_paths, seed, batch_size,
                           curve=curve)["fair_value"]
        evaluations.append((sigma, price))
        return price - target

    gap_low = price_gap(SIGMA_LOW)
    gap_high = price_gap(SIGMA_HIGH)
    if gap_low * gap_high > 0:
        raise ValueError(f"target {target} is outside the prices at sigma "
                         f"{SIGMA_LOW} ({gap_low + target:.2f}) and {SIGMA_HIGH} "
                         f"({gap_high + target:.2f})")

    # A price slope of about $1.2 per vol point means a sigma step of 1e-5
    # moves the price by about $0.001, well inside the $0.01 tolerance.
    sigma = brentq(price_gap, SIGMA_LOW, SIGMA_HIGH, xtol=1e-5)

    sigma_found, price_found = evaluations[-1]
    for s, p in evaluations:                    # the evaluation closest to target
        if abs(p - target) < abs(price_found - target):
            sigma_found, price_found = s, p
    if abs(price_found - target) > PRICE_TOLERANCE:
        raise RuntimeError(f"no sigma within ${PRICE_TOLERANCE} of {target}: "
                           f"best {price_found:.4f} at {sigma_found:.5f}")
    if verbose:
        print(f"    implied sigma {sigma_found:.4%} at {credit_spread * 10000:.0f}bp: "
              f"price {price_found:.4f}, {len(evaluations)} evaluations")
    return sigma_found, price_found, len(evaluations)
