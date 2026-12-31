# Sensitivity to missing labels

These are exploratory calculations designed after inspecting the control results and while speech recognition was still running. They use the same calls, add no significance tests and leave the [validation plan](../VALIDATION_PLAN.md) intact. They describe what follows under a condition. We have no evidence for the frequency of audible voices in the controls or the frequency of people holding several accounts.

## Which environmental files contain speech?

Suppose that at least N − k of the N controls in a given set contain no speech. We do not know which. On the files that contain no speech, consider the mean of a per-file quantity. Examples include the indicator of any emitted word and the difference in word counts before and after filtering. Use the **paired differences** to bound the latter. Optimizing each view independently can give an impossible result.

The smallest possible mean is the average of the N − k smallest values. The largest is the average of the N − k largest. Both extrema are attainable over subsets of that size. A larger subset cannot go farther in either direction. No distributional or independence assumption enters the calculation. At k = N there need be no files without speech, so the mean can be undefined. Even a known absence of intelligible speech would leave the meaning of noise or vocalizations open to judgment.

Report every k from 0 through N − 1 in the overall set and within each sound class. Show both views for all systems and the differences for each of the four systems with an extra filter. The non-MLX systems have identical views. A worst case for one system need not hold for a second system at the same time.

## What if client IDs conceal repeated people?

The account tests use one read per client. The pooled edit gap on the selected files does not depend on grouping these IDs. The interpretation of uncertainty does. We have no linkage between accounts and individual people beyond the dataset IDs.

Let d_i be the paired edit difference, n_i the reference length and r = sum(d_i) / sum(n_i). For a proposed partition P of the accounts into people, put u_i = d_i − r n_i. Define the descriptive scale

    L(P) = 100 sqrt[sum over groups G in P of (sum over i in G of u_i)^2] / sum(n_i).

This is the uncorrected linearized standard error expression under independent clusters. In contrast with the account-level estimate in the [first supplement](SENSITIVITY.md), there is no finite-sample factor. The number of groups can differ across partitions.

For a cap g on accounts per person, the maximum of L over all partitions with that cap is attained by sorting positive residuals from largest to smallest, forming blocks of g, and doing the same for absolute negative residuals separately. Leave any remainder in one final block on each side. Zeros may stand alone.

To see this, separate any group with mixed signs. Splitting it cannot decrease the sum of squares. Within one sign, take a group with the largest sum. Filling a free place by moving a positive magnitude from a smaller group increases the sum of squares. Exchanging a smaller member of the largest group with a larger member of another group also increases it. Thus some maximizing group has the g largest magnitudes, or all remaining magnitudes if fewer. Repeat on the remainder. Cauchy–Schwarz implies that the maximum is at most sqrt(g) times the singleton scale. With all residuals zero, every scale is zero.

We report the singleton scale and maxima at caps 2, 4, 8, 16, 32, 64 and the full sample size. The residuals use the observed estimates. These are bounds on a **computed scale**. They are neither bounds on true sampling variance nor corrected confidence intervals. A group chosen to maximize the expression after seeing errors cannot identify who spoke. The calculation also cannot validate the within-account swap null or address dependence between different people.
