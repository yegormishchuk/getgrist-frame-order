from dataclasses import dataclass
from itertools import combinations
import heapq
import math


def canonical(order):
    order = tuple(order)
    return min(order, order[::-1])


@dataclass(frozen=True)
class Objective:
    motion: float
    appearance: float
    triples: int

    @property
    def rank(self):
        return (self.motion, self.appearance)


def contribution(evidence, config):
    return evidence.contribution - config.displacement_weight * evidence.confidence * evidence.displacement


def evaluate_order(order, scorer, budget):
    order = canonical(order)
    terms = []
    for a, b, c in zip(order, order[1:], order[2:]):
        if not budget.can_work(scorer.config.reserve_seconds):
            return None
        evidence = scorer.score(a, b, c)
        if evidence is None:
            return None
        terms.append(contribution(evidence, scorer.config))
    appearance = 0.0
    if hasattr(scorer, 'store'):
        appearance = -math.fsum(scorer.store.distance(a, b) for a, b in zip(order, order[1:]))
    return Objective(math.fsum(terms), appearance, len(terms))


def starting_triples(store, scorer, unused, config, budget):
    k = len(unused) - 1 if len(unused) <= config.exhaustive_threshold else config.neighbors
    for b in sorted(unused):
        if not budget.can_work(config.reserve_seconds):
            return
        neighbors = store.nearest(b, unused, k)
        for a, c in combinations(neighbors, 2):
            if not budget.can_work(config.reserve_seconds):
                return
            evidence = scorer.score(a, b, c)
            if evidence is None:
                return
            if evidence.confidence >= config.reliable_confidence:
                yield contribution(evidence, config), canonical((a, b, c))


def join_fragments(fragments, scorer, store, budget):
    parts = sorted(canonical(fragment) for fragment in fragments if fragment)
    while len(parts) > 1:
        best = None
        for i, left in enumerate(parts):
            for j in range(i + 1, len(parts)):
                right = parts[j]
                for a in (left, left[::-1]):
                    for b in (right, right[::-1]):
                        if not budget.can_work(store.config.reserve_seconds):
                            return None
                        boundary = a[-2:] + b[:2]
                        terms = []
                        reliable = False
                        for x, y, z in zip(boundary, boundary[1:], boundary[2:]):
                            evidence = scorer.score(x, y, z)
                            if evidence is None:
                                return None
                            terms.append(contribution(evidence, store.config))
                            reliable |= evidence.confidence >= store.config.reliable_confidence
                        joined = canonical(a + b)
                        rank = (math.fsum(terms), -store.distance(a[-1], b[0]), tuple(-x for x in joined))
                        if best is None or rank > best[0]:
                            best = (rank, i, j, joined, reliable)
        _, i, j, joined, reliable = best
        if not reliable and hasattr(scorer, 'thumbnail_fallback_joins'):
            scorer.thumbnail_fallback_joins += 1
        parts = sorted([part for index, part in enumerate(parts) if index not in (i, j)] + [joined])
    return parts[0] if parts else ()


def best_seeds(store, scorer, unused, config, budget):
    return [order for _, order in heapq.nlargest(config.seed_count, starting_triples(store, scorer, unused, config, budget), key=lambda item: (item[0], tuple(-x for x in item[1])))]


def reconstruct(store, scorer, config, budget, initial_order):
    incumbent = tuple(initial_order)
    if len(incumbent) < 3 or not budget.can_work(config.reserve_seconds):
        return incumbent
    objective = evaluate_order(incumbent, scorer, budget)
    if objective is None:
        return incumbent
    all_frames = set(incumbent)
    original_deadline = budget.deadline
    # Reserve most of the remaining time for extending the seeds and refinement.
    now = budget.clock()
    budget.deadline = min(original_deadline, now + config.reserve_seconds + max(0, original_deadline - now - config.reserve_seconds) * 0.25)
    try:
        seeds = best_seeds(store, scorer, all_frames, config, budget)
    finally:
        budget.deadline = original_deadline
    if not seeds:
        return incumbent
    buckets = {3: [(seed,) for seed in seeds]}
    now = budget.clock()
    search_deadline = now + max(0, original_deadline - now - config.reserve_seconds) * 0.8
    while buckets and budget.can_work(config.reserve_seconds) and budget.clock() < search_deadline:
        size = min(buckets)
        states = buckets.pop(size)
        ranked = {}
        for fragments in states:
            joined = join_fragments(fragments, scorer, store, budget)
            if joined is None:
                return incumbent
            value = evaluate_order(joined, scorer, budget)
            if value is None:
                return incumbent
            if size == len(all_frames) and (value.rank, tuple(-x for x in joined)) > (objective.rank, tuple(-x for x in canonical(incumbent))):
                incumbent, objective = joined, value
            # Keep fragment structure in the identity because only the active fragment grows.
            identity = (tuple(sorted(canonical(part) for part in fragments[:-1])), canonical(fragments[-1]))
            ranked[identity] = (value.rank, fragments, joined)
        selected = sorted(ranked.values(), key=lambda item: (item[0], tuple(-x for x in item[2])), reverse=True)[:config.beam_width]
        for _, fragments, joined in selected:
            retained = getattr(scorer, 'retained_triples', None)
            if retained is not None and len(retained) < config.memory_mib * 128:
                for fragment in fragments:
                    retained.update(canonical(triple) for triple in zip(fragment, fragment[1:], fragment[2:]))
            if size == len(all_frames):
                continue
            used = {item for fragment in fragments for item in fragment}
            unused = all_frames - used
            active = fragments[-1]
            extensions = []
            k = len(unused) if len(all_frames) <= config.exhaustive_threshold else config.neighbors
            for reverse in (False, True):
                chain = active[::-1] if reverse else active
                for candidate in store.nearest(chain[-1], unused, k):
                    if not budget.can_work(config.reserve_seconds):
                        return incumbent
                    evidence = scorer.score(chain[-2], chain[-1], candidate)
                    if evidence is None:
                        return incumbent
                    if evidence.confidence >= config.reliable_confidence:
                        grown = canonical(chain + (candidate,))
                        extensions.append(fragments[:-1] + (grown,))
            if extensions:
                buckets.setdefault(size + 1, []).extend(extensions)
            else:
                new_seeds = best_seeds(store, scorer, unused, config, budget)
                if new_seeds:
                    buckets.setdefault(size + 3, []).extend(fragments + (seed,) for seed in new_seeds)
                else:
                    # No observed triple remains. Singleton fragments still preserve all files.
                    complete = join_fragments(fragments + tuple((item,) for item in sorted(unused)), scorer, store, budget)
                    if complete is None:
                        return incumbent
                    value = evaluate_order(complete, scorer, budget)
                    if value is not None and value.rank > objective.rank:
                        incumbent, objective = complete, value
    return incumbent


def refine(order, scorer, store, config, budget):
    incumbent = canonical(order)
    objective = evaluate_order(incumbent, scorer, budget)
    if objective is None:
        return tuple(order)
    motion_terms = {}
    for triple in zip(incumbent, incumbent[1:], incumbent[2:]):
        evidence = scorer.score(*triple)
        if evidence is None:
            return incumbent
        motion_terms[canonical(triple)] = contribution(evidence, scorer.config)
    appearance_terms = {}
    if hasattr(scorer, 'store'):
        appearance_terms = {tuple(sorted((a,b))): -store.distance(a,b) for a,b in zip(incumbent,incumbent[1:])}
    for _ in range(config.refinement_passes):
        improved = False
        for start in range(len(incumbent)):
            for end in range(start + 1, len(incumbent)):
                if not budget.can_work(config.reserve_seconds):
                    return incumbent
                without = incumbent[:start] + incumbent[start + 1:]
                candidates = (
                    incumbent[:start] + incumbent[start:end + 1][::-1] + incumbent[end + 1:],
                    without[:end] + (incumbent[start],) + without[end:],
                    incumbent[:start] + (incumbent[end],) + incumbent[start:end] + incumbent[end + 1:],
                )
                for candidate in candidates:
                    if not budget.can_work(config.reserve_seconds):
                        return incumbent
                    triple_keys = {canonical(triple) for triple in zip(candidate,candidate[1:],candidate[2:])}
                    candidate_terms = {key:value for key,value in motion_terms.items() if key in triple_keys}
                    for triple in sorted(triple_keys - motion_terms.keys()):
                        evidence = scorer.score(*triple)
                        if evidence is None:
                            return incumbent
                        candidate_terms[triple] = contribution(evidence, scorer.config)
                    candidate_appearance = {}
                    if hasattr(scorer, 'store'):
                        edges = {tuple(sorted((a,b))) for a,b in zip(candidate,candidate[1:])}
                        candidate_appearance = {key:value for key,value in appearance_terms.items() if key in edges}
                        for a,b in sorted(edges - appearance_terms.keys()):
                            candidate_appearance[(a,b)] = -store.distance(a,b)
                    value = Objective(math.fsum(candidate_terms.values()), math.fsum(candidate_appearance.values()), len(candidate_terms))
                    if value.rank > objective.rank:
                        verified = evaluate_order(candidate, scorer, budget)
                        if verified is None:
                            return incumbent
                        if verified.rank <= objective.rank:
                            continue
                        incumbent, objective = canonical(candidate), verified
                        motion_terms, appearance_terms = candidate_terms, candidate_appearance
                        improved = True
        if not improved:
            break
    return incumbent
