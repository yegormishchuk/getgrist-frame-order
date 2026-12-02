from collections import OrderedDict
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class MotionEvidence:
    smoothness: float
    confidence: float
    displacement: float

    @property
    def contribution(self):
        return self.confidence * (2 * self.smoothness - 1)


class MotionScorer:
    def __init__(self, store, config, budget, trace=False):
        self.store, self.config, self.budget = store, config, budget
        self.pairs = OrderedDict()
        self.triples = OrderedDict()
        self.pair_bytes = 0
        self.cache_limit = config.memory_mib * 1024**2 // 8
        self.triple_limit = max(1, config.memory_mib * 1024**2 // 8192)
        self.track_computations = 0
        self.retained_triples = set() if trace else None
        self.thumbnail_fallback_joins = 0

    def _points(self, image):
        grid = self.config.grid_size
        height, width = image.shape
        points = []
        for row in range(grid):
            for column in range(grid):
                y, end_y = row * height // grid, (row + 1) * height // grid
                x, end_x = column * width // grid, (column + 1) * width // grid
                if end_y - y < 3 or end_x - x < 3:
                    continue
                found = cv2.goodFeaturesToTrack(image[y:end_y, x:end_x], maxCorners=max(1, self.config.max_features // grid**2), qualityLevel=0.01, minDistance=4)
                if found is not None:
                    points.append(found.reshape(-1, 2) + np.float32([x, y]))
        if not points:
            return np.empty((0, 2), np.float32)
        return np.concatenate(points).astype(np.float32)

    def pair_tracks(self, center, other):
        key = (center, other)
        if key in self.pairs:
            self.pairs.move_to_end(key)
            return self.pairs[key]
        if not self.budget.can_work(self.config.reserve_seconds):
            return None
        source, target = self.store.image(center), self.store.image(other)
        points = self._points(source)
        self.track_computations += 1
        delta = np.zeros_like(points)
        valid = np.zeros(len(points), bool)
        errors = np.full(len(points), np.inf, np.float32)
        if len(points):
            settings = dict(winSize=(self.config.lk_window, self.config.lk_window), maxLevel=self.config.lk_levels, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 20, 0.01))
            tracked, status, _ = cv2.calcOpticalFlowPyrLK(source, target, points.reshape(-1, 1, 2), None, **settings)
            back, back_status, _ = cv2.calcOpticalFlowPyrLK(target, source, tracked, None, **settings)
            moved = tracked.reshape(-1, 2)
            errors = np.linalg.norm(back.reshape(-1, 2) - points, axis=1)
            height, width = source.shape
            valid = (status.ravel() > 0) & (back_status.ravel() > 0) & np.isfinite(errors) & (errors <= self.config.backtrack_error)
            valid &= (moved[:, 0] >= 0) & (moved[:, 0] < width) & (moved[:, 1] >= 0) & (moved[:, 1] < height)
            delta = moved - points
        result = (points, delta, valid, errors)
        self.pairs[key] = result
        self.pair_bytes += 1024 + sum(value.nbytes for value in result)
        while self.pair_bytes > self.cache_limit and self.pairs:
            _, removed = self.pairs.popitem(last=False)
            self.pair_bytes -= 1024 + sum(value.nbytes for value in removed)
        return result

    def score(self, a, b, c):
        key = (min(a, c), b, max(a, c))
        if key in self.triples:
            self.triples.move_to_end(key)
            return self.triples[key]
        left = self.pair_tracks(b, key[0])
        right = self.pair_tracks(b, key[2])
        if left is None or right is None:
            return None
        points, first_delta, first_valid, first_error = left
        _, second_delta, second_valid, second_error = right
        valid = first_valid & second_valid
        evidence = MotionEvidence(0.5, 0.0, 0.0)
        if np.count_nonzero(valid) >= 3:
            v1, v2 = -first_delta[valid], second_delta[valid]
            height, width = self.store.image(b).shape
            diagonal = np.hypot(height, width)
            scale = self.config.smoothness_scale * diagonal
            global1, global2 = np.median(v1, axis=0), np.median(v2, axis=0)
            global_smooth = np.exp(-np.sum((global2 - global1)**2) / (2 * scale**2))
            local_errors = np.linalg.norm((v2 - global2) - (v1 - global1), axis=1)
            # Raw motion also contributes, so coherent camera motion is preserved.
            errors = np.maximum(local_errors, np.linalg.norm(v2 - v1, axis=1))
            scores = np.exp(-errors**2 / (2 * scale**2))
            grid = self.config.grid_size
            coords = points[valid]
            cells = np.minimum(grid - 1, (coords[:, 1] * grid / height).astype(int)) * grid + np.minimum(grid - 1, (coords[:, 0] * grid / width).astype(int))
            regional = []
            for cell in np.unique(cells):
                cell_scores = np.sort(scores[cells == cell])
                # Retain a minority moving object inside a mostly stationary cell.
                regional.append(cell_scores[:max(1, len(cell_scores) // 4)].mean())
            regional = np.asarray(regional)
            regional.sort()
            local_smooth = 0.5 * regional.mean() + 0.5 * regional[:max(1, len(regional) // 4)].mean()
            smoothness = float(0.5 * global_smooth + 0.5 * local_smooth)
            return_quality = np.exp(-np.median(np.maximum(first_error[valid], second_error[valid])) / self.config.backtrack_error)
            confidence = float(valid.mean() * min(1, len(regional) / 4) * return_quality)
            displacement = float(np.median((np.linalg.norm(v1, axis=1) + np.linalg.norm(v2, axis=1)) / 2) / diagonal)
            evidence = MotionEvidence(smoothness, confidence, displacement)
        self.triples[key] = evidence
        while len(self.triples) > self.triple_limit:
            self.triples.popitem(last=False)
        return evidence
