"""Build the one-page HTML report from the outputs of analysis.py.

Run from homework/week-12:  python3 skill-run/make_report.py
"""
import base64
import html
import io
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import ListedColormap
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "homework-12-skill-run.html"
SKILL = HERE.parents[2] / ".claude" / "skills" / "cluster-report" / "SKILL.md"

r = json.loads((HERE / "results.json").read_text())
a = pd.read_csv(HERE / "assignments.csv")
hm = pd.read_csv(HERE / "heatmap_genes.csv")
crit = pd.read_csv(HERE / "criteria_all_fits.csv")

COL = {1: "#0072B2", 2: "#E69F00", 3: "#009E73", 4: "#CC79A7", 5: "#56B4E9", 6: "#D55E00"}
MARK = {lab: m for lab, m in zip(sorted(a.leukemia_type.unique()), ["o", "^", "s", "D"])}
evr = r["evr"]

# ---- figure: PCA scatter + heatmap -----------------------------------------
plt.rcParams.update({"font.size": 7.5, "font.family": "DejaVu Sans", "axes.linewidth": 0.6})
fig = plt.figure(figsize=(7.5, 2.6), dpi=220)
gs = fig.add_gridspec(2, 3, width_ratios=[1, 1.35, 0.03], height_ratios=[0.07, 1],
                      wspace=0.06, hspace=0.03, left=0.065, right=0.945, top=0.92, bottom=0.145)

ax = fig.add_subplot(gs[:, 0])
for (c, lab), g in a.groupby(["cluster", "leukemia_type"]):
    ax.scatter(g.PC1, g.PC2, s=26, c=COL[c], marker=MARK[lab], edgecolor="k", linewidth=0.4)
ax.set_xlabel(f"PC1 ({evr[0]:.0%} of variance)")
ax.set_ylabel(f"PC2 ({evr[1]:.0%} of variance)", labelpad=1)
ax.set_title("A. Samples on the first two PCs", fontsize=8, loc="left")
handles = [Line2D([], [], marker="s", ls="", color=COL[c["cluster"]],
                  label=f"Cluster {c['cluster']} (n={c['size']})") for c in r["clusters"]]
handles += [Line2D([], [], marker=m, ls="", mfc="white", mec="k", label=f"label {lab}")
            for lab, m in MARK.items()]
ax.legend(handles=handles, fontsize=6.5, frameon=False, loc="best", handletextpad=0.2,
          borderaxespad=0.2, labelspacing=0.3)
pos = ax.get_position()
ax.set_position([pos.x0, pos.y0, pos.width * 0.9, pos.height])

order = a.sort_values(["cluster", "PC1"]).index
genes = [g for g in hm.columns if g != "cluster"]
M = hm.loc[order, genes].T
# order genes by the cluster in which they are highest, then by that mean
gm = hm.groupby("cluster")[genes].mean()
gene_order = sorted(genes, key=lambda g: (gm[g].idxmax(), -gm[g].max()))
M = M.loc[gene_order]

axs = fig.add_subplot(gs[0, 1])
strip = a.loc[order, "cluster"].values[None, :]
axs.imshow(strip, aspect="auto", cmap=ListedColormap([COL[c] for c in sorted(a.cluster.unique())]))
for j, lab in enumerate(a.loc[order, "leukemia_type"].values):
    axs.scatter(j, 0, s=7, marker=MARK[lab], c="white", edgecolor="k", linewidth=0.4)
axs.set_xticks([]); axs.set_yticks([])
axs.set_title("B. 30 genes differing most between clusters (descriptive)", fontsize=8, loc="left")

axh = fig.add_subplot(gs[1, 1])
im = axh.imshow(M.values, aspect="auto", cmap="RdBu_r", vmin=-2.5, vmax=2.5, interpolation="nearest")
bounds = np.cumsum(a.cluster.value_counts().sort_index().values)[:-1]
for b in bounds:
    axh.axvline(b - 0.5, color="k", lw=0.8)
axh.set_xticks([]); axh.set_yticks([])
axh.set_xlabel("38 samples, ordered by cluster (strip: cluster colour, label marker)")
axh.set_ylabel("genes", labelpad=2)
cax = fig.add_subplot(gs[1, 2])
cb = fig.colorbar(im, cax=cax)
cb.set_label("standardized expression", fontsize=6.5, labelpad=2)
cb.ax.tick_params(labelsize=6, length=2)

buf = io.BytesIO()
fig.savefig(buf, format="png")
(HERE / "figure.png").write_bytes(buf.getvalue())
img = base64.b64encode(buf.getvalue()).decode()

# ---- text pieces -----------------------------------------------------------
w, ins = r["winner"], r["inspect"]
labs = sorted(a.leukemia_type.unique())


def pcs(c):
    idx = np.argsort(-np.abs(c["pc_shift"]))[:2]
    return ", ".join(f"PC{i+1} {'high' if c['pc_shift'][i] > 0 else 'low'} ({c['pc_shift'][i]:+.1f} SD)"
                     for i in idx if abs(c["pc_shift"][i]) >= 0.8)


rows = "".join(
    f"<tr><td><span class='sw' style='background:{COL[c['cluster']]}'></span>{c['cluster']}</td>"
    f"<td>{c['size']}</td><td>{c['silhouette']:.2f}</td>"
    + "".join(f"<td>{c['labels'].get(l, 0)}</td>" for l in labs)
    + f"<td class='l'>{pcs(c)}</td></tr>" for c in r["clusters"])

k3 = crit[crit.K == 3]
same = crit[(crit.method != "kmeans") & np.isclose(crit.silhouette, w["silhouette"], atol=5e-4)]
el = crit[crit.eligible]
k2 = crit[(crit.method == "kmeans") & (crit.K == 2)].iloc[0]
k4 = crit[(crit.method == "kmeans") & (crit.K == 4)].iloc[0]
ward3 = crit[crit.fit == "hclust:ward|K=3"].iloc[0]
avg3 = crit[crit.fit == "hclust:average|K=3"].iloc[0]
gmm3 = crit[crit.fit == "gmm:tied|K=3"].iloc[0]
spec3 = crit[(crit.method == "spectral") & (crit.K == 3)]
mis = r["misfit_samples"]
mis_txt = "; ".join(f"{m['sample_id']} (label {m['label']}, in cluster {m['cluster']}, silhouette {m['silhouette']:.2f})"
                    for m in mis)

skill_text = html.escape(SKILL.read_text())

doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Homework 12: cluster report (golub)</title>
<style>
@page {{ size: Letter; margin: 0.5in; }}
* {{ box-sizing: border-box; }}
body {{ font-family: Helvetica, Arial, sans-serif; font-size: 9.1pt; line-height: 1.27; color: #111;
       max-width: 7.5in; margin: 0 auto; padding: 0; }}
h1 {{ font-size: 14pt; margin: 0 0 1pt; }}
.sub {{ font-size: 8.6pt; color: #444; margin: 0 0 5pt; }}
h2 {{ font-size: 10pt; margin: 4pt 0 2pt; border-bottom: 0.6pt solid #999; }}
p {{ margin: 0 0 2.5pt; text-align: justify; }}
img {{ width: 100%; display: block; margin: 2pt 0 1pt; }}
.cap {{ font-size: 8.3pt; color: #333; margin-bottom: 3pt; }}
table {{ border-collapse: collapse; font-size: 8.8pt; margin: 3pt auto 2pt; }}
th, td {{ padding: 1.2pt 7pt; text-align: center; border-bottom: 0.4pt solid #ccc; }}
th {{ border-bottom: 0.8pt solid #333; border-top: 0.8pt solid #333; }}
td.l {{ text-align: left; }}
.sw {{ display: inline-block; width: 7pt; height: 7pt; margin-right: 3pt; }}
.report {{ break-after: page; page-break-after: always; }}
.appendix h2 {{ border: 0; }}
pre {{ font-size: 7.8pt; line-height: 1.25; white-space: pre-wrap; word-wrap: break-word; }}
@media screen {{ body {{ padding: 0.4in 0; }} .appendix {{ margin-top: 0.5in; border-top: 1pt solid #999; }} }}
</style></head><body>
<div class="report">
<h1>Unsupervised clustering of 38 leukemia expression profiles</h1>
<div class="sub">STAT 432 Homework 12, cluster-report skill run. Data: golub.csv. Random seed {r['seed']}.</div>

<h2>Methods and selection</h2>
<p><b>Data.</b> n = {ins['n']} samples and p = {ins['p']} gene features, with {ins['missing']} missing values (nothing imputed or
dropped). Values range from {ins['min']:.2f} to {ins['max']:.2f}; every sample has mean 0 and SD 1, consistent with data
already log-transformed and normalized per sample, while gene SDs vary from {ins['gene_sd_range'][0]:.2f} to
{ins['gene_sd_range'][1]:.2f}. The sample identifier and the leukemia label were excluded from every step before the final
interpretation.</p>
<p><b>Preprocessing (label-free, fixed before fitting).</b> Because p is far larger than n, I kept the {r['n_top_genes']}
highest-variance genes (about the top third), standardized each one (divisor n&minus;1), and applied PCA. The scree
proportions were {", ".join(f"{v:.3f}" for v in evr[:7])}, &hellip;; they flatten after the fifth, so the first {r['n_pcs']} PCs
({r['cum_evr']:.0%} of variance) were kept. All methods used this same 38 &times; {r['n_pcs']} score matrix.</p>
<p><b>Algorithms.</b> K-means (50 random starts), hierarchical clustering (Ward and average linkage), spectral clustering
(nearest-neighbor graph with 5, 8, or 10 neighbors), and Gaussian mixtures (spherical, diagonal, or tied covariance), each for K = 2 to 6:
{r['n_fits']} fits in total.</p>
<p><b>Selection rule, stated before looking at results.</b> Among fits with no cluster smaller than {3} samples and stability of at
least 0.8, take the highest mean silhouette width; treat fits within 0.01 as tied and break ties by stability, then smaller K, then the
simpler method. If no fit reaches 0.8, take the most stable. Stability is the mean adjusted Rand index (ARI) between the full-data clustering and re-clusterings of 100 random 80%
subsamples, compared on the shared samples.</p>
<p><b>Outcome.</b> {r['n_eligible']} of {r['n_fits']} fits passed both screens. <b>K-means with K = {w['K']}</b> won: silhouette
{w['silhouette']:.3f}, stability {w['stability']:.3f}, smallest cluster {w['min_size']}. Spectral clustering at K = 3 reached the same
silhouette but lower stability ({spec3.stability.min():.2f} to {spec3.stability.max():.2f}); average linkage ({avg3.silhouette:.3f},
{avg3.stability:.2f}) and the tied-covariance mixture ({gmm3.silhouette:.3f}, {gmm3.stability:.2f}) were within 0.02 in silhouette and
less stable; Ward at K = 3 ({ward3.silhouette:.3f}) missed the stability screen ({ward3.stability:.2f}). Within K-means, K = 2
({k2.silhouette:.3f}, {k2.stability:.2f}) and K = 4 ({k4.silhouette:.3f}, {k4.stability:.2f}) had lower silhouette and stability.</p>

<h2>Results</h2>
<img src="data:image/png;base64,{img}" alt="PCA scatter of samples coloured by cluster, and heatmap of 30 genes with samples ordered by cluster">
<div class="cap"><b>Figure.</b> Selected K-means clustering (K = 3). Colour shows the cluster; marker shape shows the known label, added only
after selection. In B, genes were picked using the cluster assignments, so the panel is descriptive and not a test.</div>
<table>
<tr><th>Cluster</th><th>Size</th><th>Mean silhouette</th>{"".join(f"<th>{l}</th>" for l in labs)}<th>Separating components (cluster mean vs. rest)</th></tr>
{rows}
</table>
<p>The label was compared only after selection. Assigning each cluster its majority label agrees with the known type for
{round(r['purity'] * ins['n'])} of {ins['n']} samples ({r['purity']:.0%}); the ARI against the two-class label is only {r['ari_label']:.2f}
because the ALL samples split across two clusters. The one disagreement is {mis_txt}, which sits near a cluster boundary.</p>

<h2>Interpretation and limits</h2>
<p>PC1 separates cluster 2, which holds all 11 AML samples, from the rest. PC2 splits the ALL samples into a larger group (cluster 1) and
a compact group of 8 (cluster 3), the tightest cluster by silhouette. That split is structure the two-class label does not describe: it
could reflect an ALL subtype, or equally a batch, tissue-source, or processing effect, and this data set cannot tell these apart.</p>
<p>Limits: with 38 samples, the criteria are noisy and a silhouette near 0.33 indicates moderate, overlapping structure. The result
depends on the preprocessing choices (1,000 genes, 5 PCs) and on K; K = 2 was also stable, with lower silhouette. Stability
was assessed on a fixed preprocessed matrix, so it does not capture variability from gene filtering or PCA. Labels are partial
context, not ground truth, and the clusters are not proof of biological or causal groups.</p>
</div>

<div class="appendix">
<h2>Appendix: complete text of the cluster-report skill</h2>
<pre>{skill_text}</pre>
</div>
</body></html>
"""
OUT.write_text(doc)
print("wrote", OUT, f"{len(doc)/1e3:.0f} kB")
