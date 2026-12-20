"""Extracted and modified from lm-sys/RouteLLM 0b64fdafe049e596a3f5657c219329f24af24198.
Apache-2.0, see LICENSE-RouteLLM. Only Router and ModelPair retained.
Removed heavy imports, registry and registry-dependent __str__.
"""
import abc
from dataclasses import dataclass


@dataclass
class ModelPair:
    strong: str
    weak: str


class Router(abc.ABC):
    NO_PARALLEL = False

    # Returns a float between 0 and 1 representing the value used to route to models, conventionally the winrate of the strong model.
    # If this value is >= the user defined cutoff, the router will route to the strong model, otherwise, it will route to the weak model.
    @abc.abstractmethod
    def calculate_strong_win_rate(self, prompt):
        pass

    def route(self, prompt, threshold, routed_pair):
        if self.calculate_strong_win_rate(prompt) >= threshold:
            return routed_pair.strong
        else:
            return routed_pair.weak
