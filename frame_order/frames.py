from collections import OrderedDict
import heapq
from pathlib import Path

import cv2
import numpy as np


def decode(path):
    image = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    if image is None:
        raise ValueError(f'Cannot decode PNG: {path.name}')
    if image.dtype != np.uint8:
        image = (image.astype(np.float32) / 257).astype(np.uint8)
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    if image.shape[2] == 4:
        alpha = image[:, :, 3:4].astype(np.float32) / 255
        image = np.rint(image[:, :, :3] * alpha).astype(np.uint8)
    return image


def resize(image, dimension):
    height, width = image.shape[:2]
    ratio = min(1.0, dimension / max(height, width))
    return cv2.resize(image, (max(1, round(width * ratio)), max(1, round(height * ratio))), interpolation=cv2.INTER_AREA)


class FrameStore:
    def __init__(self, directory, config):
        self.directory = Path(directory)
        self.names = sorted(path.name for path in self.directory.iterdir() if path.is_file() and path.suffix.lower() == '.png')
        if any('\n' in name or '\r' in name for name in self.names):
            raise ValueError('Frame filenames must fit on one output line')
        self.config = config
        self.cache = OrderedDict()
        self.cache_bytes = 0
        self.cache_limit = config.memory_mib * 1024**2 // 4
        self.thumbnails = []
        shape = None
        for index in range(len(self.names)):
            source = decode(self.directory / self.names[index])
            if shape is not None and shape != source.shape[:2]:
                raise ValueError('All frames must have the same dimensions')
            shape = source.shape[:2]
            self.thumbnails.append(resize(source, config.thumbnail_dimension))
            self._remember(index, cv2.cvtColor(resize(source, config.max_dimension), cv2.COLOR_BGR2GRAY))

    def _remember(self, index, image):
        self.cache[index] = image
        self.cache_bytes += image.nbytes
        while self.cache_bytes > self.cache_limit and self.cache:
            _, removed = self.cache.popitem(last=False)
            self.cache_bytes -= removed.nbytes

    def image(self, index):
        if index in self.cache:
            self.cache.move_to_end(index)
            return self.cache[index]
        source = decode(self.directory / self.names[index])
        image = cv2.cvtColor(resize(source, self.config.max_dimension), cv2.COLOR_BGR2GRAY)
        self._remember(index, image)
        return image

    def thumbnail(self, index):
        return self.thumbnails[index]

    def distance(self, a, b):
        return float(np.mean(np.abs(self.thumbnails[a].astype(np.float32) - self.thumbnails[b]))) / 255

    def nearest(self, index, unused, k):
        return sorted((item for item in unused if item != index), key=lambda item: (self.distance(index, item), item))[:k]


def thumbnail_order(store, budget):
    count = len(store.names)
    fragments = {index: (index,) for index in range(count)}
    owner = list(range(count))
    edges = []
    # Limit edge storage as well as image and motion caches on large inputs.
    edge_limit = store.config.memory_mib * 1024**2 // 256
    for a in range(count):
        for b in range(a + 1, count):
            if not budget.can_work(store.config.reserve_seconds) or len(edges) >= edge_limit:
                break
            edges.append((store.distance(a, b), a, b))
        else:
            continue
        break
    heapq.heapify(edges)
    while edges and budget.can_work(store.config.reserve_seconds):
        _, a, b = heapq.heappop(edges)
        left_id, right_id = owner[a], owner[b]
        if left_id == right_id:
            continue
        left, right = fragments[left_id], fragments[right_id]
        if a not in (left[0], left[-1]) or b not in (right[0], right[-1]):
            continue
        if left[-1] != a:
            left = left[::-1]
        if right[0] != b:
            right = right[::-1]
        fragments[left_id] = left + right
        del fragments[right_id]
        for item in right:
            owner[item] = left_id
    return tuple(item for key in sorted(fragments) for item in fragments[key])
