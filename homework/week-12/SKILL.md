---
name: cluster-report
description: Compare several clustering algorithms on a numeric data table, select one without using outcome labels, and write a one-page report on the selected clustering. Use only when the user explicitly invokes /cluster-report.
disable-model-invocation: true
---

# Cluster-and-report skill

The user supplies the data file and its column roles (identifier, optional label, features) when invoking this skill. Never assume column names, class names, or expected results.

## 1. Inspect
Report n, p, missing values, feature scales, and whether the data look already transformed or normalized. Identifier and label columns are never used for fitting, preprocessing, tuning, or method selection.

## 2. Preprocess (label-free, fixed before comparing methods)
- Impute or drop missing values and say which.
- Standardize each feature (divisor n-1) unless features are already comparable.
- If p is much larger than n, keep the highest-variance features (about the top third, or a few hundred to a thousand), then apply PCA. Choose the number of components from the scree plot or cumulative variance, not from any label or clustering result.
- Use the same preprocessed matrix for every method so that the criteria are comparable.

## 3. Algorithms (at least three)
Try at least three different algorithms, for example K-means (many random starts), hierarchical clustering (Ward and average linkage), spectral clustering, or a Gaussian mixture. Set and report a random seed. Tune each over K = 2 to about 6 (and over linkage, neighbors, or covariance type when relevant). An embedding such as PCA or UMAP alone is not a clustering method.

## 4. Choose K and the method
Use label-free criteria only:
- mean silhouette width;
- stability: the mean adjusted Rand index between the full-data clustering and clusterings of many (about 100) random 80% subsamples, evaluated on the common samples;
- avoid clusters with fewer than 3 observations;
- when useful, within-cluster sum of squares or the gap statistic.

State the selection rule before looking at results, for example: among fits with stability of at least 0.8, take the highest silhouette, then break ties by stability and simplicity. Report the winning criteria values. Do not compare against the labels to choose anything, and do not try more settings after seeing label agreement.

## 5. Interpret the selected clustering
- Only now compare the clusters with the label, if one exists, using a cross-tabulation and a simple agreement summary. Treat labels as partial context, not ground truth.
- Describe each cluster: size, silhouette, and the features or components that separate it. If features are chosen using the cluster assignments, say that the display is descriptive and not a test.
- State limitations: small sample, preprocessing and K sensitivity, possible structure unrelated to the label, and that clusters are not proof of biological or causal groups.

## 6. Report: strictly one printed page
- The entire report, including all text, figures, and tables, must fit on one printed page. Verify this by printing to PDF and counting pages, and shrink content until it fits.
- Present clustering results (assignments, plots, tables, cluster profiles) from the single selected method only.
- Other methods may be named briefly, with their criteria values summarized in a sentence, to justify the selection. Do not show their clusters.
- Use one compact figure (for example a PCA scatter plus a heatmap with samples ordered by cluster), at most one small table, and short paragraphs: Methods and selection, Results, Interpretation and limits.
- Use readable font sizes, labeled axes, a colorblind-safe palette, and no code in the report.
- Append the complete text of this skill after the report, outside the one-page limit.
