---
name: random-forest-analysis
description: Plan, fit, tune, evaluate and interpret a random forest for a classification or regression task on any tabular dataset, comparing it against simple baselines under one shared validation scheme, and write a short justified report. Use only when the user explicitly invokes /random-forest-analysis and names the data, the response and the predictors.
disable-model-invocation: true
metadata:
  version: "1.1.0"
---

# Random Forest Analysis

Work through the steps in order. Stay general: never assume a dataset, variable names or results. Every number in the report must come from code you ran in this session and printed; if you read a value off a plot, say so. Write Python (scikit-learn) unless the user asks for R (`ranger` / `tidymodels`); the same steps apply. Print the total script runtime at the end.

## 1. Frame the task

- State the observational unit, the response, and the candidate predictors in one sentence each.
- Classification if the response is categorical, regression if numeric. For classification, report class counts and proportions; for regression, report the response's range, skewness and whether a log transform is sensible.
- **Leakage check (required).** For each predictor, ask: would it be available at prediction time, and is it computed from (or measured together with) the response? Drop anything derived from the same measurement as the label. List what you dropped and why.
- **Identifiers and context variables.** IDs never enter the model, but you may decode them to build groups for the validation check in step 3. Location, time or other context variables (coordinates, dates, site) enter only if they are plausibly causal or available in deployment; otherwise drop them. If you keep one, show a refit without it.

## 2. Prepare the data

- Report missing values per column, duplicates, and impossible or placeholder values (e.g. −9999). Random forests in scikit-learn < 1.4 cannot take `NaN`: impute *inside* the pipeline (median for numeric, most frequent for categorical) and add a missing-indicator column when missingness is common (> 5 %).
- Encode categoricals with one-hot encoding (or ordinal codes for genuinely ordered levels). Collapse levels with very few rows.
- **Domain corrections and features first.** Before modelling, apply the standard corrections of the field (calibration, unit conversion, inflation, dust or background correction, per-capita scaling) and build the features experts use (ratios, differences, logs). Say why each is meaningful.
- **Avoid near-duplicate predictors.** When a derived feature is built from raw columns that carry no extra meaning (e.g. differences of measurements that share a common scale factor), keep the derived feature and drop the raw columns, or keep one representative of each group with |r| > 0.95. Report the groups.
- Deterministic row-wise features (differences, ratios, logs) may be computed before the split. Anything **fitted** (imputation, scaling, winsorizing, encoding with target information) goes inside a `Pipeline` so it is refit on training folds only.
- Do **not** scale or winsorize for the forest: trees are invariant to monotone transformations. Apply these steps only to the comparison models that need them.

## 3. Validation design (decide before fitting anything)

- Hold out a **test set** (20 %, stratified on the class for classification, `random_state` fixed). Touch it only after all tuning, and use it once for the comparison table; any later importance or partial-dependence plots are interpretation, not model selection.
- Tune on the training set with **one** `StratifiedKFold` / `KFold` object (5 folds, shuffled, fixed seed) passed to every model's `GridSearchCV`, so all models see identical folds.
- If rows are grouped (repeated subjects, sites, plates, time), use `GroupKFold` or a time-based split. If you are unsure whether grouping matters, compare grouped and ungrouped CV for the forest once and report both.
- Pick the tuning metric to match the question: macro-F1 or balanced accuracy for imbalanced classes, accuracy only for roughly balanced ones, RMSE or MAE for regression. Name it in the report.

## 4. Fit and tune the random forest

- Fix `n_estimators` large enough to stabilise (≥ 500); more trees never overfit, they only cost time. Confirm with the out-of-bag score (`oob_score=True`) that the error has flattened.
- Tune a grid of 12–30 points. Let p be the number of predictors and n_fold the training-fold size.
  - `max_features`: the main knob. Include a small value, the default (√p for classification, p/3 for regression), one value between the default and p, and p itself (= bagging).
  - `min_samples_leaf`: {1, 5, 20}. Add a value near 0.5 % of n_fold only if n_fold > 4,000. Larger leaves smooth predicted probabilities.
  - `class_weight` ∈ {None, "balanced"} for imbalanced classification.
- Plot mean CV score ± 1 SD over the grid.
- **Choosing the setting.** Take the setting with the best mean CV score. Replace it with a simpler one only if that setting is within one *standard error* of the best (SE = SD / √folds), ordering "simpler" as: `class_weight=None` before "balanced", then larger `min_samples_leaf`, then smaller `max_features`. Report both the best and the chosen setting and the score you gave up.
- Use `n_jobs=-1` and report the grid's wall-clock time.

## 5. Compare against other model families

- Default comparators, each tuned on the **same folds**:
  - baseline: majority class (classification; probabilities = training class proportions) or training mean (regression);
  - linear: L2-penalised logistic / ridge regression, C or α over a log grid of 7–13 values;
  - another non-linear family: k-NN (k ∈ {1, 5, 15, 35, 75}, uniform/distance) or histogram gradient boosting (learning rate {0.05, 0.1}, max_leaf_nodes {15, 31}, min_samples_leaf {20}).
- On the test set, report one table with: CV score (mean ± SD) of the chosen setting, and test accuracy, macro-F1, balanced accuracy, log loss and macro one-vs-rest AUC (classification), or RMSE, MAE and R² (regression).
- Show confusion matrices (counts, shaded by row proportion) for classification; a predicted-vs-observed plot and residual plot for regression.
- If the top two models differ by less than the larger CV SD, call it a tie and say which is preferable for other reasons (calibration, speed, interpretability). Do not declare a winner on noise.

## 6. Interpret

- Compute **permutation importance on the test set** (scoring = the tuning metric, ≥ 10 repeats). Report mean ± SD. Do not use impurity importance, which is biased toward continuous and high-cardinality features.
- **Correlated predictors share credit**: permuting one leaves its copies in place, so each looks unimportant. Whenever any pair has |r| > 0.8, also run a **grouped drop check**: refit on the training folds with each group of related features removed and report the change in CV score. Treat the grouped check as the primary answer to "which kind of information matters", and permutation importance as a within-model ranking.
- For the 2–3 most important features, show partial dependence (computed on the training data) or class-conditional plots, and explain the direction in domain terms.
- Describe the errors: which classes or ranges are confused, and how misclassified rows differ from the rest (one table of medians is enough).

## 7. Report (1–2 pages plus figures; move extra tables to an appendix)

1. Task, data, response, predictors, and the leakage and feature decisions.
2. Validation design and metric, with justification.
3. Tuning result: grid, best and chosen setting, CV curve.
4. Model comparison table and confusion matrix / residual plot.
5. Interpretation: grouped check, importance, top effects, error patterns.
6. Limitations: sampling or label bias, correlated predictors, extrapolation, anything the test set cannot reveal.

## Checks before you finish

- [ ] The test set was used only after every tuning decision was made.
- [ ] Every model used the same CV folds and the same train/test split.
- [ ] No fitted preprocessing step saw data outside the training folds.
- [ ] Leakage-prone variables were removed and listed; kept context variables were tested.
- [ ] Each axis of the forest grid and the chosen setting have a one-line justification; comparator grids follow step 5 or say why not.
- [ ] Correlated feature groups were reported and the grouped drop check was run when needed.
- [ ] Reported numbers match the printed output exactly; plot readings are labelled as such.
