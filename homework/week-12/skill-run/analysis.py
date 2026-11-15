"""Cluster-and-report analysis for golub.csv.

Run from homework/week-12:  python3 skill-run/analysis.py
The label column (leukemia_type) is read only in section 5, after the
method and K have been selected by label-free criteria.
"""
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from sklearn.cluster import KMeans, SpectralClustering
from sklearn.metrics import adjusted_rand_score, silhouette_samples, silhouette_score
from sklearn.mixture import GaussianMixture

warnings.filterwarnings("ignore")
SEED = 432
HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data" / "golub.csv"

# Settings fixed before any clustering result was seen ----------------------
N_TOP_GENES = 1000      # highest-variance genes kept (about the top third)
N_PCS = 5               # from the scree plot: eigenvalues flatten after PC5
K_RANGE = range(2, 7)
N_SUB, SUB_FRAC = 100, 0.8
STAB_MIN, MIN_SIZE, SIL_TIE = 0.8, 3, 0.01

# 1. Inspect -----------------------------------------------------------------
raw = pd.read_csv(DATA)
feature_cols = [c for c in raw.columns if c.startswith("gene_")]
X = raw[feature_cols]
n, p = X.shape
inspect = {
    "n": n, "p": p, "missing": int(X.isna().sum().sum()),
    "min": float(X.values.min()), "max": float(X.values.max()),
    "sample_mean_range": [float(X.mean(1).min()), float(X.mean(1).max())],
    "sample_sd_range": [float(X.std(1).min()), float(X.std(1).max())],
    "gene_sd_range": [float(X.std(0, ddof=1).min()), float(X.std(0, ddof=1).max())],
}
print("INSPECT", inspect)

# 2. Preprocess (label-free) --------------------------------------------------
var = X.var(ddof=1).sort_values(ascending=False)
top = var.index[:N_TOP_GENES]
Z = (X[top] - X[top].mean()) / X[top].std(ddof=1)        # divisor n-1
U, s, Vt = np.linalg.svd(Z.values, full_matrices=False)
evr = s**2 / np.sum(s**2)
scores = U * s
P = scores[:, :N_PCS]                                     # matrix used by every method
print("EVR", np.round(evr[:10], 3), "cum", np.round(np.cumsum(evr)[:10], 3))


# 3. Algorithms ----------------------------------------------------------------
def fit(method, param, k, M, seed, light=False):
    if method == "kmeans":
        return KMeans(k, n_init=10 if light else 50, random_state=seed).fit_predict(M)
    if method == "hclust":
        return fcluster(linkage(M, method=param), k, criterion="maxclust") - 1
    if method == "spectral":
        return SpectralClustering(k, affinity="nearest_neighbors", n_neighbors=param,
                                  assign_labels="kmeans", n_init=10,
                                  random_state=seed).fit_predict(M)
    if method == "gmm":
        return GaussianMixture(k, covariance_type=param, n_init=3 if light else 10,
                               random_state=seed).fit_predict(M)
    raise ValueError(method)


configs = ([("kmeans", None)] + [("hclust", l) for l in ("ward", "average")]
           + [("spectral", nn) for nn in (5, 8, 10)]
           + [("gmm", c) for c in ("spherical", "diag", "tied")])

rng = np.random.default_rng(SEED)
subs = [np.sort(rng.choice(n, int(round(SUB_FRAC * n)), replace=False)) for _ in range(N_SUB)]

rows, fits = [], {}
for method, param in configs:
    for k in K_RANGE:
        lab = fit(method, param, k, P, SEED)
        if len(np.unique(lab)) < k:
            continue
        aris = [adjusted_rand_score(lab[idx], fit(method, param, k, P[idx], SEED + 1 + b, True))
                for b, idx in enumerate(subs)]
        key = f"{method}{'' if param is None else ':' + str(param)}|K={k}"
        fits[key] = lab
        rows.append({"fit": key, "method": method, "param": param, "K": k,
                     "silhouette": silhouette_score(P, lab),
                     "stability": float(np.mean(aris)),
                     "min_size": int(np.bincount(lab).min())})
res = pd.DataFrame(rows)

# 4. Selection rule (stated before results) -----------------------------------
# Among fits with min cluster size >= 3 and stability >= 0.8, take the highest
# silhouette; fits within 0.01 of it are tied and are broken by stability, then
# smaller K, then simpler method (order below). If nothing reaches 0.8
# stability, take the most stable fit with min size >= 3.
simplicity = {"kmeans": 0, "hclust": 1, "gmm": 2, "spectral": 3}
res["simple"] = res.method.map(simplicity)
ok = res[(res.min_size >= MIN_SIZE) & (res.stability >= STAB_MIN)]
if len(ok):
    tied = ok[ok.silhouette >= ok.silhouette.max() - SIL_TIE]
    win = tied.sort_values(["stability", "K", "simple"], ascending=[False, True, True]).iloc[0]
else:
    win = res[res.min_size >= MIN_SIZE].sort_values("stability", ascending=False).iloc[0]
res["eligible"] = (res.min_size >= MIN_SIZE) & (res.stability >= STAB_MIN)
res.drop(columns="simple").to_csv(HERE / "criteria_all_fits.csv", index=False)
pd.set_option("display.width", 200)
print(res.drop(columns="simple").round(3).to_string())
print("WINNER", win.to_dict())

# 5. Interpret the selected clustering (labels first used here) ---------------
cl = fits[win.fit]
order = np.argsort(-np.bincount(cl))                      # relabel: 1 = largest
cl = np.array([int(np.where(order == c)[0][0]) + 1 for c in cl])
sil = silhouette_samples(P, cl)
label = raw["leukemia_type"].values
ct = pd.crosstab(pd.Series(cl, name="cluster"), pd.Series(label, name="label"))
purity = float(ct.max(axis=1).sum() / n)
ari_label = float(adjusted_rand_score(label, cl))
print(ct, "purity", purity, "ARI", ari_label)

clusters = []
for c in sorted(np.unique(cl)):
    m = cl == c
    # descriptive separation: standardized mean difference of each PC, cluster vs rest
    d = (P[m].mean(0) - P[~m].mean(0)) / P.std(0, ddof=1)
    clusters.append({"cluster": int(c), "size": int(m.sum()), "silhouette": float(sil[m].mean()),
                     "pc_shift": [float(v) for v in d],
                     "labels": {l: int(v) for l, v in ct.loc[c].items()}})

# genes that differ most between clusters (descriptive, chosen using the clusters)
gm = Z.groupby(cl).mean()
spread = (gm.max() - gm.min()).sort_values(ascending=False)
top_genes = list(spread.index[:30])

out = {"seed": SEED, "inspect": inspect, "n_top_genes": N_TOP_GENES, "n_pcs": N_PCS,
       "evr": [float(v) for v in evr[:10]], "cum_evr": float(np.cumsum(evr)[N_PCS - 1]),
       "winner": {k: (v if not isinstance(v, (np.integer, np.floating)) else v.item())
                  for k, v in win.drop("simple").to_dict().items()},
       "n_fits": int(len(res)), "n_eligible": int(res.eligible.sum()),
       "best_by_method": res.sort_values("silhouette", ascending=False).groupby("method")
                            .head(1)[["fit", "silhouette", "stability", "min_size"]].to_dict("records"),
       "crosstab": {str(c): {l: int(v) for l, v in ct.loc[c].items()} for c in ct.index},
       "purity": purity, "ari_label": ari_label, "clusters": clusters, "top_genes": top_genes,
       "misfit_samples": [{"sample_id": str(raw.sample_id[i]), "cluster": int(cl[i]),
                           "label": str(label[i]), "silhouette": float(sil[i])}
                          for i in range(n) if label[i] != ct.loc[cl[i]].idxmax()]}
(HERE / "results.json").write_text(json.dumps(out, indent=1))
pd.DataFrame({"sample_id": raw.sample_id, "cluster": cl, "silhouette": sil,
              "leukemia_type": label, **{f"PC{i+1}": P[:, i] for i in range(N_PCS)}}
             ).to_csv(HERE / "assignments.csv", index=False)
Z[top_genes].assign(cluster=cl).to_csv(HERE / "heatmap_genes.csv", index=False)
