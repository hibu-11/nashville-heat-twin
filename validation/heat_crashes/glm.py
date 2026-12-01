"""Small dependency-free count-model helpers (statsmodels is not in the project venv).

quasi_poisson(): Poisson IRLS fit with Newey-West (HAC) sandwich covariance (robust to over-dispersion and
serial correlation), the standard time-series approach for daily counts. negbin(): NB2 maximum likelihood used as
a check. Both return coefficients, standard errors and a helper for rate ratios with 95% CIs.
"""
from __future__ import annotations

import numpy as np
from scipy import optimize, special


def _irls(X, y, offset=None, it=100, tol=1e-10):
    off = np.zeros(len(y)) if offset is None else offset
    mu = np.maximum(y, 0.5) if np.all(y >= 0) else np.full(len(y), y.mean())
    eta = np.log(mu)
    b = np.zeros(X.shape[1])
    for _ in range(it):
        z = eta - off + (y - mu) / mu
        w = mu
        XtW = X.T * w
        b_new = np.linalg.lstsq(XtW @ X, XtW @ z, rcond=None)[0]
        eta = X @ b_new + off
        mu = np.exp(eta)
        if np.max(np.abs(b_new - b)) < tol:
            b = b_new
            break
        b = b_new
    return b, mu


def quasi_poisson(X, y, names, maxlags=7, offset=None):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    b, mu = _irls(X, y, offset)
    bread = np.linalg.pinv((X.T * mu) @ X)
    u = X * (y - mu)[:, None]                      # score contributions
    S = u.T @ u
    for l in range(1, maxlags + 1):                # Bartlett-weighted autocovariances
        g = u[l:].T @ u[:-l]
        S += (1 - l / (maxlags + 1)) * (g + g.T)
    V = bread @ S @ bread
    pearson = float(((y - mu) ** 2 / mu).sum() / (len(y) - X.shape[1]))
    return Fit(b, np.sqrt(np.diag(V)), V, names, mu, {"dispersion": pearson, "n": len(y)})


def negbin(X, y, names):
    """NB2 ML (log link); variance mu + alpha mu^2; model-based SEs from the observed information."""
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    b0, _ = _irls(X, y)

    def nll(p):
        b, la = p[:-1], p[-1]
        a = np.exp(la)
        mu = np.exp(X @ b)
        r = 1 / a
        return -np.sum(special.gammaln(y + r) - special.gammaln(r) - special.gammaln(y + 1)
                       + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu)))

    def grad(p):
        b, la = p[:-1], p[-1]
        a = np.exp(la)
        mu = np.exp(X @ b)
        r = 1 / a
        gb = X.T @ ((y - mu) / (1 + a * mu))
        dr = np.sum(special.digamma(y + r) - special.digamma(r) + np.log(r / (r + mu)) + 1 - (r + y) / (r + mu))
        return -np.r_[gb, dr * (-r)]          # d/dla of r = -r

    res = optimize.minimize(nll, np.r_[b0, np.log(0.05)], jac=grad, method="L-BFGS-B", options={"maxiter": 2000})
    b, a = res.x[:-1], np.exp(res.x[-1])
    mu = np.exp(X @ b)
    W = mu / (1 + a * mu)
    V = np.linalg.pinv((X.T * W) @ X)
    return Fit(b, np.sqrt(np.diag(V)), V, names, mu, {"alpha": float(a), "n": len(y), "converged": bool(res.success)})


class Fit:
    def __init__(self, b, se, V, names, mu, info):
        self.b, self.se, self.V, self.names, self.mu, self.info = b, se, V, list(names), mu, info

    def rr(self, name, scale=1.0):
        i = self.names.index(name)
        e, s = self.b[i] * scale, self.se[i] * abs(scale)
        return {"rr": float(np.exp(e)), "lo": float(np.exp(e - 1.96 * s)), "hi": float(np.exp(e + 1.96 * s)),
                "p": float(2 * (1 - special.ndtr(abs(e / s)))) if s > 0 else None}

    def lincomb(self, weights: dict):
        c = np.zeros(len(self.b))
        for k, v in weights.items():
            c[self.names.index(k)] = v
        e, s = float(c @ self.b), float(np.sqrt(c @ self.V @ c))
        return {"rr": float(np.exp(e)), "lo": float(np.exp(e - 1.96 * s)), "hi": float(np.exp(e + 1.96 * s)),
                "log": e, "se": s}
