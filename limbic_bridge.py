#!/usr/bin/env python3
"""
limbic_bridge.py -- Wire the Hermes limbic system into the dream state.

The limbic system gives the dreamer a persistent emotional state that evolves
across the dream. Each generated burst is appraised as an event, nudging the
VAD (valence, arousal, dominance) vector. The evolving affective posture is
injected back into the system prompt, coloring subsequent dream generation.

This creates an emotional feedback loop:
  dream text -> sentiment appraisal -> limbic VAD shift -> prompt nudge -> dream text

The limbic state also responds to the sleep cycle architecture:
  - NREM phases: rest() calls lower arousal, increase sleep pressure
  - REM phases: naturally higher arousal, more vivid emotional content
  - Perturbations: registered as startle/surprise events

No weight changes to the LLM -- the limbic system is a steering layer only.
"""
import sys
import os
import time
import re

# Limbic system lives in the project repo
LIMBIC_PATH = os.path.expanduser("~/projects/limbic-hermes")
if LIMBIC_PATH not in sys.path:
    sys.path.insert(0, LIMBIC_PATH)


class LimbicDreamBridge:
    """Bridge the Hermes limbic affective system into the dream harness."""

    # Lightweight sentiment lexicon for dream text appraisal.
    # Maps word patterns to (valence, arousal, dominance) contributions.
    # These are crude but sufficient for nudging, not determining, the dream.
    SENTIMENT_LEXICON = {
        # Negative valence
        "dark":      (-0.3, 0.2, 0.0),
        "fear":      (-0.5, 0.6, -0.2),
        "afraid":    (-0.5, 0.5, -0.3),
        "terror":    (-0.7, 0.8, -0.4),
        "falling":   (-0.3, 0.5, -0.2),
        "lost":      (-0.4, 0.3, -0.3),
        "alone":     (-0.4, 0.2, -0.1),
        "cold":      (-0.2, 0.1, 0.0),
        "death":     (-0.6, 0.4, -0.3),
        "blood":     (-0.4, 0.5, 0.0),
        "monster":   (-0.5, 0.6, -0.2),
        "nightmare": (-0.6, 0.7, -0.3),
        "suffocat":  (-0.6, 0.7, -0.4),
        "drown":     (-0.5, 0.6, -0.3),
        "cry":       (-0.4, 0.3, -0.2),
        "tears":     (-0.3, 0.2, -0.1),
        "pain":      (-0.5, 0.5, -0.2),
        "hurt":      (-0.4, 0.4, -0.2),
        "empty":     (-0.3, 0.1, -0.1),
        "void":      (-0.4, 0.2, -0.2),
        "shadow":    (-0.2, 0.3, 0.0),
        "chase":     (-0.3, 0.6, -0.1),
        "hide":      (-0.3, 0.4, -0.2),
        # Positive valence
        "light":     (0.3, 0.1, 0.1),
        "warm":      (0.3, 0.0, 0.1),
        "love":      (0.6, 0.3, 0.2),
        "joy":       (0.6, 0.4, 0.2),
        "happy":     (0.5, 0.3, 0.2),
        "beautiful": (0.4, 0.2, 0.1),
        "peace":     (0.5, -0.2, 0.2),
        "calm":      (0.3, -0.3, 0.2),
        "safe":      (0.4, -0.2, 0.3),
        "home":      (0.4, 0.0, 0.2),
        "fly":       (0.3, 0.4, 0.3),
        "free":      (0.4, 0.3, 0.3),
        "sun":       (0.3, 0.2, 0.1),
        "moon":      (0.2, 0.0, 0.1),
        "flower":    (0.3, 0.1, 0.1),
        "garden":    (0.3, 0.0, 0.1),
        "ocean":     (0.2, 0.2, 0.1),
        "music":     (0.3, 0.2, 0.1),
        "laugh":     (0.5, 0.4, 0.2),
        "embrace":   (0.5, 0.2, 0.2),
        "wonder":    (0.3, 0.3, 0.1),
        "golden":    (0.3, 0.1, 0.1),
        "dawn":      (0.3, 0.2, 0.1),
        # High arousal
        "sudden":    (0.0, 0.5, 0.0),
        "crash":     (-0.2, 0.7, -0.1),
        "scream":    (-0.3, 0.8, -0.2),
        "rush":      (0.1, 0.6, 0.1),
        "explode":   (-0.1, 0.7, 0.0),
        "storm":     (-0.1, 0.5, 0.0),
        "wild":      (0.1, 0.6, 0.1),
        "spin":      (0.0, 0.5, 0.0),
        "flash":     (0.0, 0.5, 0.0),
        # Low arousal / drift
        "drift":     (0.0, -0.2, 0.0),
        "float":     (0.1, -0.1, 0.1),
        "slow":      (0.0, -0.3, 0.1),
        "quiet":     (0.1, -0.3, 0.1),
        "still":     (0.0, -0.3, 0.1),
        "fade":      (-0.1, -0.2, -0.1),
        "dissolve":  (-0.1, -0.1, -0.1),
        "sleep":     (0.1, -0.4, 0.1),
        "dream":     (0.0, 0.0, 0.0),  # neutral, it's everywhere
    }

    def __init__(self, profile_name=None, intensity=0.6, enabled=True):
        """
        Args:
            profile_name: Remedy profile for limbic temperament (e.g. 'nux-moschata').
                          None uses 'default'.
            intensity: How strongly the affective posture influences the prompt (0-1).
            enabled: If False, the bridge is a no-op (for machines without limbic-hermes).
        """
        self.enabled = enabled
        self.intensity = intensity
        self.profile_name = profile_name or "default"
        self._limbic = None
        self._available = False
        self._load()

    def _load(self):
        """Try to import and initialize the limbic system."""
        if not self.enabled:
            return
        try:
            from limbic_hermes.core import LimbicSystem
            from limbic_hermes.prompts import render_limbic_prefix
            from limbic_hermes.profiles import full_remedy_library

            # Verify the profile exists, fall back to default
            lib = full_remedy_library()
            if self.profile_name not in lib:
                # Try underscore -> hyphen conversion
                alt = self.profile_name.replace("_", "-")
                if alt in lib:
                    self.profile_name = alt
                else:
                    print(f"[limbic] Profile '{self.profile_name}' not found, using 'default'")
                    self.profile_name = "default"

            self._limbic = LimbicSystem(profile_name=self.profile_name)
            self._render_prefix = render_limbic_prefix
            self._available = True
            print(f"[limbic] Loaded profile '{self.profile_name}' for dream affective steering")
        except Exception as e:
            print(f"[limbic] Warning: limbic-hermes not available: {e}")
            print("[limbic] Dreams will run without affective steering.")
            self._available = False

    @property
    def available(self):
        return self._available

    def appraise_dream_burst(self, text):
        """
        Analyze dream text and estimate raw VAD values for the limbic event.
        Returns (valence, arousal, dominance) each in [-1, 1].
        """
        words = re.findall(r"[a-z]+", text.lower())
        if not words:
            return 0.0, 0.0, 0.0

        v_total = 0.0
        a_total = 0.0
        d_total = 0.0
        matches = 0

        for word in words:
            # Check exact match and prefix match (e.g., "suffocating" -> "suffocat")
            for key, (v, a, d) in self.SENTIMENT_LEXICON.items():
                if word == key or word.startswith(key):
                    v_total += v
                    a_total += a
                    d_total += d
                    matches += 1
                    break

        if matches == 0:
            return 0.0, 0.0, 0.0

        # Normalize by match count, dampen extremes
        n = max(matches, 3)
        valence = max(-0.8, min(0.8, v_total / n))
        arousal = max(-0.5, min(0.8, a_total / n))
        dominance = max(-0.5, min(0.5, d_total / n))

        return valence, arousal, dominance

    def observe_burst(self, text, phase="REM", importance=0.5):
        """
        Feed a dream burst into the limbic system as an event.
        The dream text is appraised for emotional content, and the
        resulting VAD delta is applied to the limbic state.
        """
        if not self._available:
            return

        v, a, d = self.appraise_dream_burst(text)

        # REM bursts are more emotionally intense (higher importance)
        if phase == "REM":
            importance = min(1.0, importance + 0.2)
        elif phase.startswith("NREM-3"):
            importance = max(0.1, importance - 0.2)

        self._limbic.observe_event(
            kind="dream_burst",
            description=f"Dream phase {phase}: {text[:80]}...",
            raw_valence=v,
            raw_arousal=a,
            raw_dominance=d,
            importance=importance,
        )
        self._limbic.update()

    def observe_perturbation(self, strategy, description):
        """Register a perturbation as a startle/surprise event."""
        if not self._available:
            return

        self._limbic.observe_event(
            kind="dream_perturbation",
            description=description,
            raw_valence=0.1,      # mild positive -- novelty
            raw_arousal=0.4,      # arousal spike -- startle
            raw_dominance=-0.1,   # slight loss of control
            importance=0.7,
        )
        self._limbic.update()

    def observe_phase_transition(self, old_phase, new_phase):
        """Register a sleep cycle phase transition."""
        if not self._available:
            return

        if new_phase.startswith("NREM"):
            # Entering deep sleep -- rest and consolidate
            self._limbic.rest(duration_sec=2.0)
            self._limbic.observe_event(
                kind="sleep_transition",
                description=f"Transitioning to {new_phase}",
                raw_valence=0.1,
                raw_arousal=-0.3,
                raw_dominance=0.1,
                importance=0.4,
            )
        elif new_phase == "REM":
            # Entering REM -- arousal rises
            self._limbic.observe_event(
                kind="sleep_transition",
                description="Entering REM sleep",
                raw_valence=0.0,
                raw_arousal=0.3,
                raw_dominance=0.0,
                importance=0.5,
            )
        self._limbic.update()

    def set_circadian(self, hour):
        """Set the circadian hour for neurochemistry (melatonin, cortisol rhythms)."""
        if not self._available:
            return
        self._limbic.set_circadian_hour(hour)

    def get_affective_prompt_prefix(self):
        """
        Get the limbic affective posture as a prompt prefix.
        This is appended to the system prompt to nudge the dream's
        emotional coloring without overriding the dream instruction.
        """
        if not self._available:
            return ""

        state = self._limbic.get_state()
        prefix = self._render_prefix(state, self.intensity)

        # Adapt for dream context: rephrase "respond" instructions as "dream"
        prefix = prefix.replace("Respond with", "Dream with")
        prefix = prefix.replace("Respond in", "Dream in")
        prefix = prefix.replace("Keep pace", "Let the dream pace")
        prefix = prefix.replace("Slow down", "Let the dream slow")
        prefix = prefix.replace("Be concise", "Let the dream be spare")
        prefix = prefix.replace("Be deliberate", "Let the dream be deliberate")
        prefix = prefix.replace("Offer to continue", "Let the dream reach outward")
        prefix = prefix.replace("Give the user space", "Let the dream retreat inward")
        prefix = prefix.replace("Double-check assumptions", "Let the dream question itself")
        prefix = prefix.replace("proceed with well-grounded confidence", "flow with dreamlike certainty")
        prefix = prefix.replace("Use slightly fuller explanations", "Let the dream swell with imagery")
        prefix = prefix.replace("Current internal state", "Dream emotional state")

        return prefix

    def get_state(self):
        """Return the current limbic state dict for logging."""
        if not self._available:
            return {}
        return self._limbic.get_state()

    def get_summary(self):
        """Return a compact summary for logging/display."""
        if not self._available:
            return "limbic: unavailable"
        state = self._limbic.get_state()
        vad = state.get("vad", {})
        return (
            f"limbic: {state.get('dominant_affect', '?')} "
            f"(V={vad.get('valence', 0):+.2f} "
            f"A={vad.get('arousal', 0):.2f} "
            f"D={vad.get('dominance', 0):.2f}) "
            f"load={state.get('allostatic_load', 0):.2f}"
        )