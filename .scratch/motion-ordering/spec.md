# Motion-based frame ordering

## Agreed scope

Evaluate candidate continuations in the context of the current pair of frames. Each motion assessment reports a motion score and a separate observation confidence. Future methods may contribute evidence about the same candidate.

For the first version, accept either the original order or its complete reversal as a correct reconstruction. Choosing the original playback direction is deferred.

## Resource budget

Use an initial runtime budget of 60 seconds, 1 GiB of memory, and one CPU. Make the resource settings easy to change. Target 300-frame clips for the initial benchmark, with additional measurements on 30- and 100-frame inputs. These are development targets whose feasibility must be measured.

For tracking, resize images to at most 320 pixels on the longer side while preserving aspect ratio. Make this maximum dimension configurable.

First assemble a complete thumbnail-based ordering, then use motion search and refinement to improve the incumbent complete ordering within the remaining budget. Preserve the best complete ordering after each improvement. Reserve time for finalization and output. Validate the runtime target on the selected benchmark size.

## Search

Use beam search to retain several partial sequences when more than one continuation looks plausible. Tune the beam width on clips with a known order.

Before pruning the beam, merge partial sequences that are identical up to complete reversal. Sequences with the same frames in a different internal order remain distinct.

Rank chains of equal length by the sum of their triple contributions. Extending either end adds the contribution of the newly formed triple. For a fixed chain, the score is independent of the order in which its ends were extended.

Start from several triples selected by motion. For a candidate middle frame B, score distinct possible neighbors A and C using the tracks from B into A and C. Treat A–B–C and C–B–A as one starting hypothesis. Extend each retained sequence at either end by scoring the new triple formed there.

Consider every frame as a possible middle frame. For shortlisted search, find its k closest other frames by exact thumbnail comparison and evaluate each unordered pair of candidates as the two ends. Make k configurable. For n frames and k candidates per center, initialization requires n(n−1)/2 thumbnail comparisons, nk directed pair tracks with backward checks, and nk(k−1)/2 triple evaluations. On short clips the exhaustive reference uses k = n−1.

When no candidate offers reliable motion evidence, allow the search to start a separate fragment. Assemble fragments at their ends and include each input frame exactly once. Low confidence alone does not establish a shot boundary.

When motion gives no preference at a fragment join, choose the admissible endpoint pair with the most similar thumbnails. Record this fallback in internal diagnostics and break ties deterministically by filename.

If no reliable starting triple exists, treat the remaining frames as singleton fragments and apply the same join rule. This also covers inputs of one or two frames.

For short clips, score every unused frame by motion. For long clips, shortlist candidates by thumbnail similarity before tracking motion. Compare the shortlist against the full candidate set on short clips and measure how often it retains the true next frame. The shortlist size and the length threshold are open.

At either end, select up to k nearest candidates from the frames still unused in that hypothesis. Skip occupied neighbors when filling the shortlist. Compute any missing pair tracks on demand and reuse them across hypotheses.

After assembling a complete sequence, try single-frame relocations and segment reversals. Accept only changes that improve the full sequence objective and limit the number of passes. Measure adjacency recovery before and after this refinement because an improved objective can still reduce true ordering accuracy.

## Motion evidence

Represent smoothness s and observation confidence c on the interval [0, 1]. The motion contribution is c × (2s − 1). Zero confidence gives a neutral contribution, and low confidence weakens both favorable and unfavorable evidence. Other methods may later contribute additional terms. Specify the mapping from measured errors to s and c in the technical design, then calibrate on the tuning set. Keep these parameters together with k, beam width, image dimensions, and resource settings.

Use both coherent movement across the image, such as a camera pan, and local movement relative to that background, such as a passing cyclist.

Weakly prefer the smaller displacement when two continuations offer comparable smoothness and confidence. This helps distinguish adjacent frames from equally smooth sequences that skip frames.

For each triple A, B, C, use sparse Lucas–Kanade optical flow to track the same points from B into both A and C. Compare their displacements in temporal order. Reuse pairwise tracks across triples.

Check each track by tracking back to B. Use the return error and the spatial coverage of reliable points when assessing motion evidence. Aggregate evidence by image region so a densely textured patch cannot dominate solely through its point count.

## Evaluation

Use separate tuning and held-out evaluation sets, split by source video. Include synthetic clips with known motion and real clips covering camera motion, moving objects, stops, and shot cuts. Tune parameters on the tuning set and report final results on the held-out set.

For each clip with at least two frames, report the fraction of original adjacent frame pairs present in the prediction, counting either orientation. Also record whether the full prediction matches the original order or its reversal.

In local evaluation, treat frames with identical decoded pixels as interchangeable while preserving their multiplicity. Compute adjacency recovery using multiset intersection of unordered neighboring content pairs. Full-order matching compares the content sequence in either direction. Output validation still requires every input filename exactly once. Approximate visual similarity does not establish equivalence.

Include a clip with a known order in which a ball bounces and the true continuation changes direction abruptly. Record whether the correct continuation survives among the retained partial sequences after the bounce and whether the final predicted order preserves the bounce.

## Approaches considered

Pixel-distance path optimization, spectral ordering, and learned order prediction were considered alongside motion-based ordering. The selected initial method uses tracked motion across triples. Thumbnail similarity supplies candidate selection and a complete fallback. Additional scoring methods may be added later.

Starting-pair strategies considered were exhaustive pairs, globally closest thumbnail pairs, and mutual-neighbor pairs. The selected strategy scores starting triples centered on every frame. Neighbor mutuality is optional implementation exploration, not a prerequisite for admitting a candidate.

## Technical design

The user approved these technical choices after the builder check.

- Keep the existing Docker input and output contract. Use Python with CPU OpenCV and NumPy for tracking and numerical work. Dependencies are installed when building the image. Write diagnostics to stderr and filenames only to stdout.
- Initialize a complete filename ordering immediately, then improve it using thumbnails before expensive tracking. Check the remaining budget between bounded work batches. Preserve the existing complete incumbent whenever a proposed replacement has not been fully evaluated.
- Compare complete orders using the same objective over every consecutive triple, irrespective of the fragment boundaries used during construction. Splitting a fragment cannot remove a triple's contribution from the completed objective. Use thumbnail similarity to resolve motion-neutral comparisons. Apply the smaller-displacement preference consistently with a calibrated weight. All comparison rules must be reversal invariant and deterministic.
- Grow one fragment at a time inside each hypothesis. If neither end has a reliable continuation, retain that fragment and seed another from the unused frames. Before ranking fragmented hypotheses with equal numbers of used frames, provisionally join their fragments using the endpoint join rule and evaluate every consecutive triple in that provisional order, including triples crossing joins. Thus an m-frame hypothesis always has m−2 contributions when m >= 3. Provisional joins may change as fragments grow. Cache scores and recompute affected triples. Never silently replace an unevaluated join with a zero score. On completion, use the same join and scoring rules. A fragment boundary records missing evidence and grants no score bonus.
- Bound image and track caches. Decode and resize images on demand, set tracking-library thread counts explicitly, and use container limits when measuring CPU and memory. Report timing from process startup through output. Treat deadline management as cooperative and reserve finalization time. Test maximum operation latency rather than promising hard real-time termination.
- An empty valid input produces empty output. Inputs of one or two frames use the complete fallback. Input validation failures produce a nonzero exit status with diagnostics. Partial or interrupted candidate evaluations never replace the complete incumbent.

## Builder choices and calibration

The builder selects initial thumbnail dimensions, feature counts, pyramid settings, regional aggregation and background-motion estimation formulas, smoothness scales, confidence thresholds, beam width, seed count, exhaustive-search threshold, cache limits, and refinement pass limits. Record these choices in the technical design and configuration. Calibrate on tuning clips and measure sensitivity before selecting defaults.

Evaluate both fixed k and exhaustive candidate selection on small clips. Report candidate recall, recovery before and after refinement, elapsed time, and peak memory alongside the main quality metrics. Track motion globally and locally without allowing a stationary textured region to suppress independently moving objects through feature count alone.

The development metrics are local measures. The external grading formula and maximum input size are unspecified in README. The motion smoothness prior assumes approximately regular sampling, which must be stress-tested using frame skips and variable apparent speed.

## Review status

The user confirmed shared understanding and approved the technical design. The builder check found no remaining planning blockers after provisional fragment joins were specified. Implementation has not started.
