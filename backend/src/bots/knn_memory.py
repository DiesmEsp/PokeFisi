import json
import math
from typing import List, Tuple


class KNNMemory:
    def __init__(self, k: int = 5, max_size: int = 5000):
        self.k = k
        self.max_size = max_size
        self.experiences: List[Tuple[List[float], float]] = []

    def add(self, features: List[float], outcome: float) -> None:
        self.experiences.append((features, outcome))
        if len(self.experiences) > self.max_size:
            self._prune()

    def predict(self, features: List[float]) -> float:
        if not self.experiences:
            return 0.0
        n = min(self.k, len(self.experiences))
        distances = sorted(
            ((self._euclidean(features, mf), out) for mf, out in self.experiences),
            key=lambda x: x[0],
        )
        neighbors = distances[:n]
        if neighbors[0][0] < 1e-9:
            return neighbors[0][1]
        weights = [1.0 / d for d, _ in neighbors]
        total = sum(weights)
        if total == 0:
            return sum(o for _, o in neighbors) / len(neighbors)
        return sum(w * o for w, (_, o) in zip(weights, neighbors)) / total

    def size(self) -> int:
        return len(self.experiences)

    def save_json(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.experiences, f, ensure_ascii=False)

    def load_json(self, path: str) -> None:
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.experiences = [(feat, out) for feat, out in data]
        except (FileNotFoundError, json.JSONDecodeError):
            self.experiences = []

    def _prune(self) -> None:
        self.experiences = self.experiences[-self.max_size // 2 :]

    @staticmethod
    def _euclidean(a: List[float], b: List[float]) -> float:
        return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))
