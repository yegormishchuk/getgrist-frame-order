import cv2
import numpy as np


def texture(seed=1, size=128):
    random = np.random.default_rng(seed)
    return cv2.GaussianBlur(random.integers(0, 256, (size, size), dtype=np.uint8), (3, 3), 0)


def shifted(image, x):
    return cv2.warpAffine(image, np.float32([[1, 0, x], [0, 1, 0]]), (image.shape[1], image.shape[0]), borderMode=cv2.BORDER_REFLECT)


class ImageStore:
    def __init__(self, images, config):
        self.images = images
        self.names = [str(i) for i in range(len(images))]
        self.config = config

    def image(self, index):
        return self.images[index]
