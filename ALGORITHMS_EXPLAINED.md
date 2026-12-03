# Algorithms explained

The outputs below are indicators for investigation. None proves that a row is wrong.

## Z-score
For value `x`, mean `μ`, and population standard deviation `σ`, `z=(x-μ)/σ`. ANOFIND flags `|z| > threshold` (default 3 for the statistical module). It assumes a meaningful numeric scale and is most interpretable for roughly symmetric, light-tailed data. Outliers move the mean and standard deviation, which can mask other outliers. Constant columns use a safe denominator and do not divide by zero. Example: if μ=50 and σ=10, x=85 has z=3.5.

## Modified Z-score
`M = 0.6745 × (x - median) / MAD`, with `MAD=median(|x-median|)`. Median and MAD resist extreme values better than mean/std. ANOFIND uses the same configurable absolute threshold; common practice often uses a threshold around 3.5, so tune for the domain. It is undefined in a useful sense when MAD=0; implementation uses a safe denominator, so constant-heavy data deserves manual review.

## IQR
`IQR=Q3-Q1`; Tukey fences are `Q1 - 1.5×IQR` and `Q3 + 1.5×IQR`. Values outside are flagged. Example Q1=10, Q3=18 gives fences -2 and 30; 42 is a candidate. IQR tolerates skew better than z-score but fixed fences may be poor for naturally heavy-tailed or multimodal populations. ANOFIND calculates each column separately.

## Isolation Forest
Isolation Forest repeatedly chooses a feature and a split point. Anomalies are isolated in fewer splits, yielding shorter average path lengths. In scikit-learn the fitted model returns labels and a score; ANOFIND negates `score_samples` so larger values are more unusual. The implementation imputes missing numeric values with median, scales using RobustScaler, uses 150 trees and a fixed seed, and exposes `contamination` to set the expected flagged fraction. It works without a parametric distribution but can struggle with rare legitimate subgroups, poor features and high-dimensional noise. Contamination is a modeling choice, not measured prevalence.

## Local Outlier Factor (LOF)
LOF compares the local reachability density of a point with that of its `k` neighbors. A point much less dense than neighbors has a high outlier factor. ANOFIND uses `LocalOutlierFactor`, limits `k` to `n-1`, imputes and robust-scales numeric fields, and negates `negative_outlier_factor_` for positive unusualness. LOF is local and can identify a point in a global dense area if its neighborhood is sparse; it is sensitive to `k`, density variation, and dataset size. Tiny datasets are skipped.

## Ensemble anomaly analysis
A simple ensemble can combine detector votes (for example, flag when at least two methods agree), or normalized ranks. ANOFIND currently allows users to compare detectors but does not persist an ensemble score. Agreement raises investigation priority; correlated methods and shared bad features mean agreement is not independent evidence.

## Kolmogorov-Smirnov two-sample test
The two-sample KS statistic is `D = sup_x |F₁(x)-F₂(x)|`, the maximum gap between empirical CDFs. The test produces a p-value under a continuous-distribution null. ANOFIND uses SciPy `ks_2samp` and reports D as effect size. It is suited to numerical distributions, but ties, large samples, repeated testing, and insignificant business impact must be considered. The application calls drift when D meets threshold and p<.05.

## Population Stability Index (PSI)
For bins i, `PSI = Σ (current_i - reference_i) × ln(current_i/reference_i)`. It summarizes change across chosen bins; smoothing avoids log zero. Small values are often treated as little change and larger values as stronger change, but cutoffs depend on domain and binning. PSI is not implemented in the live comparison API; it is a planned extension.

## Chi-square test
For categorical counts, Pearson `χ² = Σ (observed-expected)²/expected` tests whether two distributions differ. Expected cell counts should be sufficiently large; sparse categories need pooling or another method. It can be overly sensitive with large samples. Not currently used by the live drift endpoint.

## Jensen-Shannon divergence
With distributions P,Q and midpoint M=(P+Q)/2, `JSD(P,Q)=½ KL(P||M)+½ KL(Q||M)`. It is symmetric and finite for distributions with zero-probability categories under appropriate smoothing. ANOFIND unions categories, builds normalized frequencies and calculates JSD for categorical columns. It is a divergence score rather than a p-value; the current configurable threshold is an effect threshold, not a universal standard.

## Selection guide
Use univariate IQR or modified Z-score for quick column inspection; Z-score for roughly normal features; Isolation Forest for multivariate numeric combinations; LOF where local density matters; KS for numerical reference/current distribution comparison; JSD for categorical shift. Check sample size, missingness, business context, feature semantics, and effect size before acting.
