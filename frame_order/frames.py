from collections import OrderedDict
import heapq
import struct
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
    def __init__(self, directory, config, budget=None):
        self.directory = Path(directory)
        self.names = sorted(path.name for path in self.directory.iterdir() if path.is_file() and path.suffix.lower() == '.png')
        if any('\n' in name or '\r' in name for name in self.names):
            raise ValueError('Frame filenames must fit on one output line')
        self.config = config
        self.budget = budget
        self.cache = OrderedDict()
        self.cache_bytes = 0
        self.cache_limit = config.memory_mib * 1024**2 // 8
        self.thumbnails = OrderedDict()
        self.thumbnail_bytes = 0
        self.thumbnail_limit = config.memory_mib * 1024**2 // 16
        shape = None
        for index in range(len(self.names)):
            with (self.directory / self.names[index]).open('rb') as source:
                header = source.read(24)
            if len(header) != 24 or header[:8] != b'\x89PNG\r\n\x1a\n' or header[12:16] != b'IHDR':
                raise ValueError(f'Invalid PNG header: {self.names[index]}')
            width, height = struct.unpack('>II', header[16:24])
            if not width or not height:
                raise ValueError(f'Invalid PNG dimensions: {self.names[index]}')
            if shape is not None and shape != (height, width):
                raise ValueError('All frames must have the same dimensions')
            shape = (height, width)

    def _remember(self, index, image):
        if index in self.cache:
            self.cache_bytes -= self.cache.pop(index).nbytes
        self.cache[index] = image
        self.cache_bytes += image.nbytes
        while self.cache_bytes > self.cache_limit and self.cache:
            _, removed = self.cache.popitem(last=False)
            self.cache_bytes -= removed.nbytes

    def image(self, index):
        if index in self.cache:
            self.cache.move_to_end(index)
            return self.cache[index]
        return self._load(index)

    def _load(self, index):
        source = decode(self.directory / self.names[index])
        image = cv2.cvtColor(resize(source, self.config.max_dimension), cv2.COLOR_BGR2GRAY)
        self._remember(index, image)
        thumbnail = resize(source, self.config.thumbnail_dimension)
        if index in self.thumbnails:
            self.thumbnail_bytes -= self.thumbnails.pop(index).nbytes
        self.thumbnails[index] = thumbnail
        self.thumbnail_bytes += thumbnail.nbytes
        while self.thumbnail_bytes > self.thumbnail_limit and len(self.thumbnails) > 1:
            _, removed = self.thumbnails.popitem(last=False)
            self.thumbnail_bytes -= removed.nbytes
        return image

    def thumbnail(self, index):
        if index not in self.thumbnails:
            self._load(index)
        self.thumbnails.move_to_end(index)
        return self.thumbnails[index]

    def distance(self, a, b):
        return float(np.mean(np.abs(self.thumbnail(a).astype(np.float32) - self.thumbnail(b)))) / 255

    def nearest(self, index, unused, k):
        ranked = []
        for item in sorted(unused):
            if self.budget is not None and not self.budget.can_work(self.config.reserve_seconds):
                break
            if item != index:
                ranked.append((self.distance(index, item), item))
        ranked.sort()
        return [item for _, item in ranked[:k]]


def thumbnail_order(store, budget):
    count = len(store.names)
    fragments = {index: (index,) for index in range(count)}
    owner = list(range(count))
    edges = []
    # Limit edge storage as well as image and motion caches on large inputs.
    edge_limit = store.config.memory_mib * 1024**2 // 2048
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
