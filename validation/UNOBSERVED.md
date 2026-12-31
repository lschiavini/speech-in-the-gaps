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

## How far could the signed totals move if accounts belong to the same person?

We added this diagnostic **after** [publishing the three account results](https://github.com/lschiavini/speech-in-the-gaps/blob/50390b882aaa16229580ea9c2c2616f36a1d1745/validation/ACCOUNTS.md). The 24 rows use the same three edit differences, the same kept outputs and the same eight caps per comparison as the scale check. This adds no new point estimates, hypothesis family or rejection decisions. We report all caps. The earlier sign counts, Holm adjustment and intervals remain unchanged.

The residual scale above does not give a bound on the fraction of extreme sign assignments. We can bound this fraction directly. For any fixed partition P of the selected IDs into groups of size at most g, use one independent fair sign per group. Sum the signed group totals of the **raw** edit differences d_i. Call this random sum X(P) and put T = |sum d_i|. Consider the quantity

    H(g) = max over such P of Pr( |X(P)| >= T ).

The probability counts all sign assignments, including ties. The statistic is an algebraic exercise on these observed numbers. For a randomization interpretation, the two systems must be exchangeable under simultaneous swaps within each true group, independently between groups. A cap on IDs alone does not imply that assumption. We have no independent evidence for a particular cap. The partition that maximizes one comparison could be impossible in practice.

### A feasible lower bound

For each sign separately, sort the nonzero d_i in descending absolute value. Take consecutive blocks of g and a final partial block if necessary. Call this partition Q, with zero differences placed in singleton groups. The larger of the exact tail fractions for Q and for singletons is a lower bound on H(g). Any construction feasible at a smaller cap also remains feasible at a larger one. The construction uses the observed differences. It makes no assertion about actual identities.

### A uniform upper bound

The grouping Q maximizes the expectation of **every convex function of the signed sum** over these partitions. Here is a direct proof. Condition on the signed sum z of all other groups. For a convex function f, the average of f(z + a) and f(z − a) is even and convex as a function of a, hence nondecreasing for a ≥ 0.

1. Split a mixed group into its positive and negative parts of magnitudes a and b. The resulting absolute contribution is |a − b| or a + b with equal probabilities. Previously it was always |a − b|. The conditional expectation cannot decrease.
2. Within a sign, consider two group magnitudes a ≥ b. With independent signs their combined magnitude is either a + b or a − b. Moving mass from the smaller to the larger group while preserving the sum cannot decrease the expectation. Fill a largest group up to g and swap out any smaller members in exchange for larger ones elsewhere. Repeating on the remainder gives Q. Empty groups can be discarded.

The indicator of an extreme signed sum is **not convex**. The tail for Q need not equal the maximum. Instead bound the indicator by a convex function. For each 0 ≤ q < T, write [y]+ = max(y, 0). Then

    H(g) <= min(1, E[ (|X(Q)| − q)+ ] / (T − q)).

We minimize the right side. This positive-part construction is related to the [buffered probability of exceedance](https://doi.org/10.1137/15M1042644). We use a non-strict event and a direct inequality, including when the threshold is an atom. With integer differences it suffices to check zero and the support points of |X(Q)| below T. Between consecutive points the right side before truncation is a ratio of two affine functions, so it is monotone or constant. Beyond the last point below T it is nondecreasing. For T = 0 every assignment qualifies.

### Audit and interpretation

Compute each distribution with integer counts and evaluate the bounds as rational numbers. Compare the singleton result with the planned exact calculation. On small synthetic data, enumerate the partitions and sign assignments and check both bounds. The resulting range concerns the **largest** tail fraction possible under this grouping constraint. The lower endpoint need not bound a particular unobserved partition from below. The upper endpoint applies to every permitted partition, but need not be sharp. With no cap one group may include every ID and its tail fraction equals one.

These checks address a possible dependence within people. They cannot address dependence across people due to source, content or recording conditions. They are separate from the bootstrap and supply no replacement confidence intervals.

### Results and reproduction

[All 24 rows](../evidence/validation/account-swap-bounds.csv) include rational endpoints, decimals rounded outward, the feasible fraction for Q and the minimizing q when the convex bound is below one. At a cap of one the partition is known, so the lower and upper endpoints are the same exact singleton probability. At higher caps the lower endpoint is the largest feasible fraction seen up to that cap. The column named witness_cap records which partition supplied it. The upper endpoint uses the convex bound. The check uses the same nonzero signed pairs as the planned tests, with zero differences contributing nothing.

For example, at a cap of eight the proportion of extreme sign assignments is at most 0.000427 in English, 0.0000402 in Italian and 0.01211 in Portuguese. At a cap of 32 a feasible arrangement already gives a Portuguese proportion above 0.165. We have no basis for preferring either cap. A bound here is not a probability that a speaker has multiple accounts.

A small counterexample shows why the distinction matters. With edit differences −4, 1, 2 and 3 and a cap of two, Q gives the three block totals −4, 5 and 1. The two-sided fraction at a threshold of two is 3/4 for Q but 7/8 for singletons. Grouping 3 with 1 and leaving −4 and 2 as separate blocks gives probability 1. A grouping that maximizes the expected convex function need not maximize an indicator.

Run these commands at the repository root with Python 3.14 and NumPy 2.5.5. The first rebuilds the table from per-call counts. The second enumerates all partitions and signed assignments for small examples, including the counterexample.

~~~sh
python -m validation.grouped
python -m unittest test_validation.GroupedAssignments
~~~
