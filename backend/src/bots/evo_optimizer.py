"""Motor de optimización evolutiva para el bot DIFICIL.

Reemplaza el método KNN con un algoritmo evolutivo que optimiza
los pesos de la heurística de puntuación a través de las batallas.

Arquitectura:
    - Individual: un genoma = vector de 7 pesos [w_hp, w_speed, w_type, w_state, w_risk, switch_base, switch_hp_scale]
    - Población: 20 individuos
    - Evolución: torneo (k=3), cruce BLX-α (α=0.5), mutación gaussiana (σ=0.1), elitismo (top 2)
    - Fitness: resultado de batalla (victoria + HP restante - HP rival)
    - Persistencia: auto-save a evolution_population.json tras cada learn_from_battle()
"""

from __future__ import annotations

import json
import math
import os
import random
from typing import Dict, List, Optional, Tuple

NUM_WEIGHTS = 7
WEIGHT_BOUNDS = [(0.0, 1.0)] * NUM_WEIGHTS

DEFAULT_INDIVIDUAL = [
    0.55,  # w_hp
    0.10,  # w_speed
    0.25,  # w_type
    0.10,  # w_state
    0.30,  # w_risk
    0.50,  # switch_base
    0.30,  # switch_hp_scale
]

POP_SIZE = 20
MUTATION_SIGMA = 0.1
ELITE_COUNT = 2
TOURNAMENT_SIZE = 3
BLX_ALPHA = 0.5


class Individual:
    """Un genoma candidato: vector de pesos para la heurística de puntuación."""

    __slots__ = ("weights", "fitness", "age")

    def __init__(
        self,
        weights: Optional[List[float]] = None,
        fitness: float = 0.0,
        age: int = 0,
    ) -> None:
        if weights is not None:
            self.weights = [min(max(w, 0.0), 1.0) for w in weights]
        else:
            self.weights = [random.random() for _ in range(NUM_WEIGHTS)]
        self.fitness = fitness
        self.age = age

    def normalize(self) -> None:
        """Normaliza los primeros 5 pesos (heurísticos) a suma = 1.0."""
        heur = self.weights[:5]
        total = sum(heur)
        if total > 0:
            norm = [h / total for h in heur]
        else:
            norm = [1.0 / 5] * 5
        self.weights = norm + self.weights[5:]

    def clone(self) -> Individual:
        """Crea una copia independiente de este individuo."""
        return Individual(
            weights=list(self.weights),
            fitness=self.fitness,
            age=self.age,
        )

    def mutate(self, sigma: float = MUTATION_SIGMA) -> Individual:
        """Retorna un nuevo individuo con mutación gaussiana aplicada."""
        child = self.clone()
        for i in range(NUM_WEIGHTS):
            child.weights[i] += random.gauss(0, sigma)
            child.weights[i] = min(max(child.weights[i], 0.0), 1.0)
        child.normalize()
        child.age = self.age + 1
        child.fitness = 0.0
        return child

    def crossover(self, other: Individual, alpha: float = BLX_ALPHA) -> Tuple[Individual, Individual]:
        """BLX-α crossover: genera dos hijos a partir de dos padres."""
        c1_w = []
        c2_w = []
        for i in range(NUM_WEIGHTS):
            low = min(self.weights[i], other.weights[i])
            high = max(self.weights[i], other.weights[i])
            interval = high - low
            ext = interval * alpha
            r1 = random.uniform(low - ext, high + ext)
            r2 = random.uniform(low - ext, high + ext)
            r1 = min(max(r1, 0.0), 1.0)
            r2 = min(max(r2, 0.0), 1.0)
            c1_w.append(r1)
            c2_w.append(r2)
        c1 = Individual(weights=c1_w, age=max(self.age, other.age) + 1)
        c2 = Individual(weights=c2_w, age=max(self.age, other.age) + 1)
        c1.normalize()
        c2.normalize()
        return c1, c2

    def to_dict(self) -> Dict[str, object]:
        return {
            "weights": list(self.weights),
            "fitness": self.fitness,
            "age": self.age,
        }

    @staticmethod
    def from_dict(data: Dict[str, object]) -> Individual:
        return Individual(
            weights=[float(w) for w in data["weights"]],
            fitness=float(data.get("fitness", 0.0)),
            age=int(data.get("age", 0)),
        )


class Population:
    """Maneja la colección de individuos y las operaciones evolutivas."""

    def __init__(self, individuals: Optional[List[Individual]] = None) -> None:
        self.individuals: List[Individual] = individuals or []

    def size(self) -> int:
        return len(self.individuals)

    def best(self) -> Optional[Individual]:
        if not self.individuals:
            return None
        return max(self.individuals, key=lambda ind: ind.fitness)

    def worst_fitness(self) -> float:
        if not self.individuals:
            return 0.0
        return min(ind.fitness for ind in self.individuals)

    def initialize(self, size: int = POP_SIZE) -> None:
        """Crea una población inicial con individuos aleatorios + el default como semilla."""
        self.individuals = []
        default_added = False
        for _ in range(size):
            ind = Individual()
            ind.normalize()
            self.individuals.append(ind)
        self.individuals[0] = Individual(weights=list(DEFAULT_INDIVIDUAL))
        self.individuals[0].normalize()
        for i in range(1, min(4, size)):
            noisy = Individual(weights=[
                min(max(w + random.uniform(-0.1, 0.1), 0.0), 1.0)
                for w in DEFAULT_INDIVIDUAL
            ])
            noisy.normalize()
            self.individuals[i] = noisy

    def evolve(
        self,
        pop_size: int = POP_SIZE,
        elite_count: int = ELITE_COUNT,
        sigma: float = MUTATION_SIGMA,
    ) -> None:
        """Una generación de evolución: selección → cruce → mutación → reemplazo."""
        if self.size() < 2:
            return

        sorted_inds = sorted(self.individuals, key=lambda ind: -ind.fitness)
        new_pop: List[Individual] = sorted_inds[:elite_count]

        while len(new_pop) < pop_size:
            p1 = self._tournament_selection()
            p2 = self._tournament_selection()
            c1, c2 = p1.crossover(p2)
            c1 = c1.mutate(sigma)
            c2 = c2.mutate(sigma)
            new_pop.append(c1)
            if len(new_pop) < pop_size:
                new_pop.append(c2)

        self.individuals = new_pop[:pop_size]

    def _tournament_selection(self, k: int = TOURNAMENT_SIZE) -> Individual:
        candidates = random.sample(self.individuals, min(k, len(self.individuals)))
        return max(candidates, key=lambda ind: ind.fitness)

    def to_dict(self) -> List[Dict[str, object]]:
        return [ind.to_dict() for ind in self.individuals]

    @staticmethod
    def from_dict(data: List[Dict[str, object]]) -> Population:
        return Population(individuals=[Individual.from_dict(d) for d in data])


class EvolutionaryOptimizer:
    """Interfaz principal para el bot. Gestiona la población y la persistencia."""

    def __init__(
        self,
        pop_size: int = POP_SIZE,
        sigma: float = MUTATION_SIGMA,
        elite_count: int = ELITE_COUNT,
    ) -> None:
        self.pop_size = pop_size
        self.sigma = sigma
        self.elite_count = elite_count
        self.population = Population()
        self.population.initialize(pop_size)
        self._generation = 0

    def get_best_weights(self) -> List[float]:
        """Retorna los pesos del mejor individuo (o los default si no hay)."""
        best = self.population.best()
        if best is not None and best.fitness > 0:
            return best.weights
        return list(DEFAULT_INDIVIDUAL)

    def get_best(self) -> Individual:
        best = self.population.best()
        if best is None:
            best = Individual(weights=list(DEFAULT_INDIVIDUAL))
            best.normalize()
        return best

    def mutate_for_exploration(
        self, base: Individual, num_variants: int = 5
    ) -> List[Individual]:
        """Genera N variantes mutadas para micro-evolución online durante la batalla."""
        return [base.mutate(sigma=self.sigma * 0.5) for _ in range(num_variants)]

    def evolve(self) -> None:
        """Avanza una generación evolutiva completa."""
        self.population.evolve(
            pop_size=self.pop_size,
            elite_count=self.elite_count,
            sigma=self.sigma,
        )
        self._generation += 1

    def update_fitness(self, won: bool, own_hp: float, opp_hp: float, own_max: float, opp_max: float) -> float:
        """Calcula y asigna fitness al mejor individuo, y actualiza la población."""
        hp_ratio = own_hp / max(own_max, 1)
        opp_ratio = opp_hp / max(opp_max, 1)
        fitness = (100.0 if won else 0.0) + hp_ratio * 50.0 - opp_ratio * 30.0

        best = self.population.best()
        if best is not None:
            best.fitness = fitness

        return fitness

    def get_diversity(self) -> float:
        """Desviación estándar promedio entre los pesos de la población (métrica de diversidad)."""
        if self.population.size() < 2:
            return 0.0
        mean_w = [0.0] * NUM_WEIGHTS
        for ind in self.population.individuals:
            for i, w in enumerate(ind.weights):
                mean_w[i] += w
        mean_w = [m / self.population.size() for m in mean_w]
        var = 0.0
        for ind in self.population.individuals:
            for i, w in enumerate(ind.weights):
                var += (w - mean_w[i]) ** 2
        return math.sqrt(var / (self.population.size() * NUM_WEIGHTS))

    # ──────────────────────── Persistencia ────────────────────────

    SAVE_PATH = os.path.join(os.path.dirname(__file__), "evolution_population.json")

    def save(self, path: str = "") -> None:
        path = path or self.SAVE_PATH
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "generation": self._generation,
                        "population": self.population.to_dict(),
                    },
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
        except Exception:
            pass

    def load(self, path: str = "") -> None:
        path = path or self.SAVE_PATH
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.population = Population.from_dict(data["population"])
            self._generation = int(data.get("generation", 0))
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            self.population = Population()
            self.population.initialize(self.pop_size)
            self._generation = 0
