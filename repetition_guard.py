#!/usr/bin/env python3
"""
repetition_guard.py -- Detect and break repetition loops in LLM output.

Based on the research that LLM repetition is a stable attractor of the
decoding operator (Mishra 2025) and that autonomous loops converge to
generic motifs (Hintze et al. 2025, Patterns).

This module monitors generated text for pathological repetition and
provides perturbation strategies to keep the dream alive without
killing the session.
"""
import random
import re
from collections import Counter


class RepetitionGuard:
    """Monitor text for repetition attractors and provide perturbations."""

    def __init__(self, ngram_sizes=None, threshold=3, min_tokens=200):
        self.ngram_sizes = ngram_sizes or [4, 6, 8]
        self.threshold = threshold
        self.min_tokens = min_tokens
        self.history = []          # all generated tokens (as words)
        self.total_perturbations = 0
        self.consecutive_clean = 0  # cycles without a detected loop

    def _tokenize(self, text):
        """Simple whitespace + punctuation tokenizer."""
        return re.findall(r"\S+", text)

    def check(self, new_text):
        """
        Check if new_text triggers a repetition attractor.
        Returns (is_looping, details) where details is a dict of diagnostics.
        """
        tokens = self._tokenize(new_text)
        self.history.extend(tokens)

        if len(self.history) < self.min_tokens:
            return False, {"reason": "insufficient_tokens",
                           "token_count": len(self.history)}

        # Check the most recent window for n-gram repetition
        window = self.history[-2000:] if len(self.history) > 2000 else self.history
        worst = {"ngram_size": 0, "max_repeat": 0, "sample": ""}

        for n in self.ngram_sizes:
            if len(window) < n * self.threshold:
                continue
            ngrams = []
            for i in range(len(window) - n + 1):
                ngrams.append(tuple(window[i:i + n]))
            counts = Counter(ngrams)
            if counts:
                top_ngram, top_count = counts.most_common(1)[0]
                if top_count > worst["max_repeat"]:
                    worst = {"ngram_size": n,
                             "max_repeat": top_count,
                             "sample": " ".join(top_ngram[:6])}

        is_looping = worst["max_repeat"] >= self.threshold
        if is_looping:
            self.consecutive_clean = 0
        else:
            self.consecutive_clean += 1

        return is_looping, worst

    def perturb(self, strategy, config=None):
        """
        Generate a perturbation based on the chosen strategy.
        Returns a dict with parameters for the harness to apply.
        """
        self.total_perturbations += 1
        config = config or {}

        if strategy == "temperature_spike":
            spike = random.uniform(0.3, 0.6)
            return {
                "strategy": "temperature_spike",
                "temp_delta": spike,
                "description": f"Temperature +{spike:.2f} for next burst",
            }

        elif strategy == "dream_turn":
            phrases = config.get("dream_turn_phrases", [])
            if phrases:
                phrase = random.choice(phrases)
                return {
                    "strategy": "dream_turn",
                    "inject_text": phrase,
                    "description": f"Inject dream turn: '{phrase[:40]}...'",
                }

        elif strategy == "window_shift":
            return {
                "strategy": "window_shift",
                "drop_fraction": 0.25,
                "description": "Drop oldest 25% of context window",
            }

        elif strategy == "reseed":
            seeds = config.get("dream_seeds", [])
            if seeds:
                seed = random.choice(seeds)
                return {
                    "strategy": "reseed",
                    "inject_text": seed,
                    "description": "Fresh dream seed injected",
                }

        return {"strategy": "none", "description": "No perturbation available"}

    def next_strategy(self, strategies=None):
        """Pick the next perturbation strategy in rotation."""
        strategies = strategies or [
            "temperature_spike", "dream_turn",
            "window_shift", "reseed"
        ]
        idx = self.total_perturbations % len(strategies)
        return strategies[idx]

    def stats(self):
        """Return monitoring statistics."""
        return {
            "total_tokens": len(self.history),
            "total_perturbations": self.total_perturbations,
            "consecutive_clean_cycles": self.consecutive_clean,
        }