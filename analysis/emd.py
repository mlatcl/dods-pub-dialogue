"""Document EMD with cosine ground cost on centroids, MDS, PERMANOVA, and PERMDISP."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Sequence

import numpy as np


def cosine_ground_cost(centroids: np.ndarray) -> np.ndarray:
    """Pairwise cosine distance between L2-normalised cluster centroids.

    Parameters
    ----------
    centroids:
        Array of shape (k, d). Rows should already be L2-normalised
        (write-up embeds then L2-normalises; k-means on that space).
    """
    x = np.asarray(centroids, dtype=float)
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    norms = np.maximum(norms, 1e-12)
    x = x / norms
    sim = np.clip(x @ x.T, -1.0, 1.0)
    cost = 1.0 - sim
    np.fill_diagonal(cost, 0.0)
    return cost


def euclidean_ground_cost(centroids: np.ndarray) -> np.ndarray:
    """Pairwise Euclidean distance between cluster centroids."""
    x = np.asarray(centroids, dtype=float)
    diff = x[:, None, :] - x[None, :, :]
    cost = np.linalg.norm(diff, axis=-1)
    np.fill_diagonal(cost, 0.0)
    return cost


def emd_pair(a: np.ndarray, b: np.ndarray, ground_cost: np.ndarray) -> float:
    """Exact EMD between two histograms on a shared support.

    Uses POT ``ot.emd2`` when installed, otherwise solves the transport
    linear programme with ``scipy.optimize.linprog`` (HiGHS).
    """
    a = np.maximum(np.asarray(a, dtype=float), 0.0)
    b = np.maximum(np.asarray(b, dtype=float), 0.0)
    c = np.asarray(ground_cost, dtype=float)
    sa = float(a.sum())
    sb = float(b.sum())
    if sa <= 0.0 or sb <= 0.0:
        return 0.0
    a = a / sa
    b = b / sb
    try:
        import ot

        return float(ot.emd2(a, b, c))
    except ImportError:
        pass
    from scipy.optimize import linprog

    n, m = c.shape
    rows = np.zeros((n, n * m))
    for i in range(n):
        rows[i, i * m : (i + 1) * m] = 1.0
    # Drop the largest-mass column equality so the system is full rank while
    # keeping the implied residual mass bounded well away from zero.
    pivot = int(np.argmax(b))
    keep = [j for j in range(m) if j != pivot]
    cols = np.zeros((len(keep), n * m))
    for r, j in enumerate(keep):
        cols[r, j::m] = 1.0
    a_eq = np.vstack([rows, cols])
    b_eq = np.concatenate([a, b[keep]])
    c_flat = c.ravel()
    res = linprog(c_flat, A_eq=a_eq, b_eq=b_eq, bounds=(0, None), method="highs")
    # Concentrated PPCA weights at small σ² leave masses far below HiGHS's
    # default feasibility tolerance (1e-7). The transport problem is still
    # feasible; retry with a tighter tolerance before treating it as a failure.
    if not res.success:
        for tol in (1e-8, 1e-10, 1e-12):
            res = linprog(
                c_flat,
                A_eq=a_eq,
                b_eq=b_eq,
                bounds=(0, None),
                method="highs",
                options={
                    "primal_feasibility_tolerance": tol,
                    "dual_feasibility_tolerance": tol,
                },
            )
            if res.success:
                break
    if not res.success:
        raise RuntimeError(f"EMD linear programme failed: {res.message}")
    return max(0.0, float(res.fun))


def _highs_warmstart_emd_matrix(
    distributions: np.ndarray,
    ground_cost: np.ndarray,
    *,
    max_workers: int = 8,
) -> np.ndarray:
    """Solve all pairwise EMDs via dual-simplex warm-started HiGHS instances."""
    from scipy import sparse
    from scipy.optimize._highspy import _core as _h

    m_docs, n = distributions.shape
    d_mat = np.zeros((m_docs, m_docs), dtype=float)
    if m_docs <= 1 or n == 0:
        return d_mat

    normed = np.zeros((m_docs, n), dtype=np.float64)
    nonzero_doc = np.zeros(m_docs, dtype=bool)
    for i in range(m_docs):
        row = np.maximum(distributions[i], 0.0)
        s = float(row.sum())
        if s > 0.0:
            normed[i] = row / s
            nonzero_doc[i] = True

    valid_i = [i for i in range(m_docs) if nonzero_doc[i]]
    if len(valid_i) <= 1:
        return d_mat

    if n == 1:
        return d_mat

    r_idx = np.repeat(np.arange(n), n)
    c_idx = np.arange(n * n)
    c_r = np.tile(np.arange(n), n) + n
    a_sp = sparse.csc_matrix(
        (np.ones(2 * n * n), (np.concatenate([r_idx, c_r]), np.concatenate([c_idx, c_idx]))),
        shape=(2 * n, n * n),
    )[: 2 * n - 1, :].tocsc()
    indptr = a_sp.indptr.astype(np.int32)
    indices = a_sp.indices.astype(np.int32)
    data = a_sp.data.astype(np.float64)
    c_flat = np.asarray(ground_cost, dtype=np.float64).ravel()

    n_chunks = min(max(1, int(max_workers)), max(1, len(valid_i) - 1))
    chunks: List[List[tuple[int, int]]] = [[] for _ in range(n_chunks)]
    loads = [0] * n_chunks
    for pos, doc_i in enumerate(valid_i):
        rem = len(valid_i) - pos - 1
        if rem <= 0:
            continue
        w = int(np.argmin(loads))
        chunks[w].append((pos, doc_i))
        loads[w] += rem

    def solve_chunk(items: List[tuple[int, int]]) -> List[tuple[int, int, float]]:
        if not items:
            return []
        lp = _h.HighsLp()
        lp.num_col_ = n * n
        lp.num_row_ = 2 * n - 1
        lp.a_matrix_.num_col_ = n * n
        lp.a_matrix_.num_row_ = 2 * n - 1
        lp.a_matrix_.format_ = _h.MatrixFormat.kColwise
        lp.col_cost_ = c_flat
        lp.col_lower_ = np.zeros(n * n, dtype=np.float64)
        lp.col_upper_ = np.full(n * n, _h.kHighsInf, dtype=np.float64)
        first_i = items[0][1]
        rhs0 = np.concatenate([normed[first_i], normed[first_i][:-1]]).astype(np.float64)
        lp.row_lower_ = rhs0
        lp.row_upper_ = rhs0
        lp.a_matrix_.start_ = indptr
        lp.a_matrix_.index_ = indices
        lp.a_matrix_.value_ = data

        solver = _h._Highs()
        opts = _h.HighsOptions()
        opts.output_flag = False
        opts.presolve = "off"
        solver.passOptions(opts)
        solver.passModel(lp)

        out: List[tuple[int, int, float]] = []
        for pos, i in items:
            ai = normed[i]
            sa = float(ai.sum())
            for r in range(n):
                v = float(ai[r])
                solver.changeRowBounds(r, v, v)
            for j in valid_i[pos + 1 :]:
                bj = normed[j].copy()
                piv = int(np.argmax(bj))
                bj[piv] = max(0.0, bj[piv] + (sa - float(bj.sum())))
                rem_last = sa - float(bj[:-1].sum())
                if rem_last < 0.0 and piv != n - 1:
                    bj[piv] = max(0.0, bj[piv] + rem_last)
                for r in range(n - 1):
                    v = float(bj[r])
                    solver.changeRowBounds(n + r, v, v)
                solver.run()
                if solver.getModelStatus() == _h.HighsModelStatus.kOptimal:
                    val = max(0.0, float(solver.getInfo().objective_function_value))
                else:
                    val = emd_pair(ai, normed[j], ground_cost)
                out.append((i, j, val))
        return out

    with ThreadPoolExecutor(max_workers=n_chunks) as ex:
        for batch in ex.map(solve_chunk, chunks):
            for i, j, val in batch:
                d_mat[i, j] = val
                d_mat[j, i] = val
    return d_mat


def emd_distance_matrix(
    distributions: np.ndarray,
    ground_cost: np.ndarray,
    *,
    max_workers: int = 8,
) -> np.ndarray:
    """Pairwise EMD between rows of ``distributions`` (simplex over k clusters)."""
    p = np.asarray(distributions, dtype=float)
    c = np.asarray(ground_cost, dtype=float)
    n_docs = p.shape[0]
    if n_docs <= 1:
        return np.zeros((n_docs, n_docs), dtype=float)
    try:
        import ot

        d = np.zeros((n_docs, n_docs), dtype=float)
        normed = np.zeros_like(p, dtype=float)
        valid = np.zeros(n_docs, dtype=bool)
        for i in range(n_docs):
            row = np.maximum(p[i], 0.0)
            s = float(row.sum())
            if s > 0.0:
                normed[i] = row / s
                valid[i] = True
        for i in range(n_docs):
            if not valid[i]:
                continue
            for j in range(i + 1, n_docs):
                if not valid[j]:
                    continue
                dist = float(ot.emd2(normed[i], normed[j], c))
                d[i, j] = d[j, i] = max(0.0, dist)
        return d
    except ImportError:
        pass

    if c.shape[0] == c.shape[1] and n_docs >= 4:
        try:
            return _highs_warmstart_emd_matrix(p, c, max_workers=max_workers)
        except Exception:
            pass

    d = np.zeros((n_docs, n_docs), dtype=float)
    for i in range(n_docs):
        for j in range(i + 1, n_docs):
            dist = emd_pair(p[i], p[j], c)
            d[i, j] = dist
            d[j, i] = dist
    return d


def classical_mds(
    distance_matrix: np.ndarray,
    n_components: int = 2,
) -> Dict[str, Any]:
    """Classical (Torgerson–Gower) multidimensional scaling on a symmetric distance matrix."""
    d = np.asarray(distance_matrix, dtype=float)
    n = d.shape[0]
    k = max(1, int(n_components))
    if n == 0:
        return {"coords": [], "eigenvalues": [], "variance_explained": []}
    if n == 1:
        return {
            "coords": [[0.0] * k],
            "eigenvalues": [0.0] * k,
            "variance_explained": [0.0] * k,
        }

    a = -0.5 * (d ** 2)
    h = np.eye(n) - np.full((n, n), 1.0 / n)
    b = h @ a @ h
    eigvals, eigvecs = np.linalg.eigh(b)
    order = np.argsort(eigvals)[::-1]
    eigvals = eigvals[order]
    eigvecs = eigvecs[:, order]

    pos_total = float(np.sum(eigvals[eigvals > 0.0]))
    coords = np.zeros((n, k), dtype=float)
    evals_out: List[float] = []
    var_exp: List[float] = []
    for r in range(k):
        if r < n and eigvals[r] > 1e-12:
            vec = eigvecs[:, r].copy()
            # Deterministic sign: largest-magnitude entry positive
            piv = int(np.argmax(np.abs(vec)))
            if vec[piv] < 0.0:
                vec = -vec
            coords[:, r] = vec * np.sqrt(float(eigvals[r]))
            evals_out.append(float(eigvals[r]))
            var_exp.append(float(eigvals[r]) / pos_total if pos_total > 0.0 else 0.0)
        else:
            evals_out.append(0.0)
            var_exp.append(0.0)

    return {
        "coords": [[float(v) for v in row] for row in coords.tolist()],
        "eigenvalues": evals_out,
        "variance_explained": var_exp,
    }


def permanova(
    distance_matrix: np.ndarray,
    groups: Sequence[Any],
    *,
    n_permutations: int = 9999,
    seed: int = 0,
) -> Dict[str, Any]:
    """One-way PERMANOVA (Anderson 2001) on a symmetric pairwise distance matrix."""
    d = np.asarray(distance_matrix, dtype=float)
    labels = np.asarray([str(g) for g in groups], dtype=object)
    n = d.shape[0]
    uniq, inv = np.unique(labels, return_inverse=True)
    g_count = len(uniq)
    if n <= g_count or g_count < 2:
        return {
            "n": int(n),
            "n_groups": int(g_count),
            "df_among": max(0, int(g_count - 1)),
            "df_within": max(0, int(n - g_count)),
            "ss_total": 0.0,
            "ss_among": 0.0,
            "ss_within": 0.0,
            "r2": 0.0,
            "pseudo_f": 0.0,
            "pvalue": 1.0,
            "n_permutations": int(n_permutations),
        }

    d2 = d ** 2
    ss_total = float(d2.sum()) / (2.0 * n)
    sizes = np.bincount(inv).astype(float)
    arange_n = np.arange(n)

    def within_ss(g_inv: np.ndarray) -> float:
        m_ind = np.zeros((g_count, n), dtype=float)
        m_ind[g_inv, arange_n] = 1.0
        quad = np.einsum("gi,ij,gj->g", m_ind, d2, m_ind)
        return float(np.sum(quad / (2.0 * sizes)))

    ss_within = within_ss(inv)
    ss_among = max(0.0, ss_total - ss_within)
    r2 = ss_among / ss_total if ss_total > 0.0 else 0.0
    df_a = g_count - 1
    df_w = n - g_count
    pseudo_f = (ss_among / df_a) / (ss_within / df_w) if ss_within > 1e-15 else 0.0

    n_perm = max(0, int(n_permutations))
    if n_perm > 0 and ss_total > 0.0:
        rng = np.random.default_rng(int(seed))
        # Since ss_total, df_a, df_w are permutation-invariant, F(perm) >= F_obs
        # iff ss_within(perm) <= ss_within_obs.
        exceed = 0
        for _ in range(n_perm):
            perm = rng.permutation(inv)
            if within_ss(perm) <= ss_within + 1e-12:
                exceed += 1
        pvalue = float(1 + exceed) / float(1 + n_perm)
    else:
        pvalue = 1.0

    return {
        "n": int(n),
        "n_groups": int(g_count),
        "df_among": int(df_a),
        "df_within": int(df_w),
        "ss_total": float(ss_total),
        "ss_among": float(ss_among),
        "ss_within": float(ss_within),
        "r2": float(r2),
        "pseudo_f": float(pseudo_f),
        "pvalue": float(pvalue),
        "n_permutations": int(n_perm),
    }


def permdisp(
    distance_matrix: np.ndarray,
    groups: Sequence[Any],
    *,
    n_permutations: int = 9999,
    seed: int = 0,
) -> Dict[str, Any]:
    """Multivariate homogeneity of group dispersions (Anderson 2006 / betadisper).

    Evaluates PCoA distance-to-centroid with small-sample bias correction
    ``sqrt(n_g / (n_g - 1))`` across groups with ``n_g >= 2`` (singleton
    groups have zero within-group degrees of freedom and are reported as
    ``None`` in ``group_mean_dispersion``).
    """
    d = np.asarray(distance_matrix, dtype=float)
    labels = np.asarray([str(g) for g in groups], dtype=object)
    uniq_all, inv_all = np.unique(labels, return_inverse=True)
    counts_all = np.bincount(inv_all)

    keep_groups = {str(g) for g, cnt in zip(uniq_all, counts_all) if int(cnt) >= 2}
    group_disp_out: Dict[str, float | None] = {str(g): None for g in uniq_all}

    mask = np.array([str(g) in keep_groups for g in labels], dtype=bool)
    d_sub = d[np.ix_(mask, mask)]
    g_sub = labels[mask]
    n = d_sub.shape[0]
    uniq, inv = np.unique(g_sub, return_inverse=True)
    g_count = len(uniq)
    if n <= g_count or g_count < 2:
        return {
            "n": int(n),
            "n_groups": int(g_count),
            "f_stat": 0.0,
            "pvalue": 1.0,
            "n_permutations": int(n_permutations),
            "group_mean_dispersion": group_disp_out,
        }

    sizes = np.bincount(inv).astype(float)
    a = -0.5 * (d_sub ** 2)
    h = np.eye(n) - np.full((n, n), 1.0 / n)
    b = h @ a @ h
    eigvals, eigvecs = np.linalg.eigh(b)
    pos = eigvals > 1e-12
    neg = eigvals < -1e-12
    u_pos = eigvecs[:, pos] * np.sqrt(eigvals[pos])[None, :] if np.any(pos) else np.zeros((n, 0))
    u_neg = eigvecs[:, neg] * np.sqrt(-eigvals[neg])[None, :] if np.any(neg) else np.zeros((n, 0))

    z = np.zeros(n, dtype=float)
    for g_i in range(g_count):
        idx = np.flatnonzero(inv == g_i)
        ng = float(idx.size)
        c_pos = u_pos[idx].mean(axis=0, keepdims=True)
        c_neg = u_neg[idx].mean(axis=0, keepdims=True)
        d2 = ((u_pos[idx] - c_pos) ** 2).sum(axis=1) - ((u_neg[idx] - c_neg) ** 2).sum(axis=1)
        z[idx] = np.sqrt(np.maximum(d2, 0.0) * (ng / (ng - 1.0)))
        group_disp_out[str(uniq[g_i])] = float(z[idx].mean())

    grand = float(z.mean())
    df_a = g_count - 1
    df_w = n - g_count

    def anova_f(g_inv: np.ndarray) -> float:
        means = np.bincount(g_inv, weights=z) / sizes
        ss_b = float(np.sum(sizes * (means - grand) ** 2))
        ss_e = float(np.sum((z - means[g_inv]) ** 2))
        return (ss_b / df_a) / (ss_e / df_w) if ss_e > 1e-15 else 0.0

    f_obs = anova_f(inv)
    n_perm = max(0, int(n_permutations))
    if n_perm > 0:
        rng = np.random.default_rng(int(seed))
        exceed = sum(1 for _ in range(n_perm) if anova_f(rng.permutation(inv)) >= f_obs - 1e-12)
        pvalue = float(1 + exceed) / float(1 + n_perm)
    else:
        pvalue = 1.0

    return {
        "n": int(n),
        "n_groups": int(g_count),
        "f_stat": float(f_obs),
        "pvalue": float(pvalue),
        "n_permutations": int(n_perm),
        "group_mean_dispersion": group_disp_out,
    }
