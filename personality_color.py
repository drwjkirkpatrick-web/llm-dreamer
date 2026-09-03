#!/usr/bin/env python3
"""
personality_color.py -- Remedy personality coloring for dreams.

Wraps the dream seed with a Hermes remedy personality system prompt,
coloring the dream's voice, imagery, and emotional register.

Uses the 100-remedy database from the remedy_personality_picker skill.
Any of the 100+ personalities can color a dream.
"""
import sys
import os
import importlib


class PersonalityColorer:
    """Load and apply remedy personalities to dream prompts."""

    def __init__(self, personality_module_path=None):
        self._loaded = False
        self.personality_prompts = {}
        self.remedy_database = {}
        self.emojis = {}
        self.module_path = personality_module_path or os.path.expanduser(
            "~/.hermes/skills/remedy_personality_picker/scripts/session_personality.py"
        )
        self._load()

    def _load(self):
        """Import the personality database from the Hermes skill."""
        try:
            sys.path.insert(0, os.path.dirname(self.module_path))
            mod = importlib.import_module("session_personality")
            self.personality_prompts = mod.PERSONALITY_PROMPTS
            try:
                sys.path.insert(0, os.path.dirname(self.module_path))
                eng_mod = importlib.import_module("personality_engine")
                self.remedy_database = eng_mod.REMEDY_DATABASE
            except Exception:
                pass
            self._loaded = True
        except Exception as e:
            print(f"[personality] Warning: could not load personality database: {e}")
            print("[personality] Dreams will run without personality coloring.")
            self._loaded = False

    @property
    def available(self):
        """Return list of available remedy IDs."""
        return sorted(self.personality_prompts.keys())

    def get_personality_prompt(self, remedy_id):
        """Get the system-prompt modifier for a given remedy."""
        if not self._loaded:
            return None
        return self.personality_prompts.get(remedy_id)

    def get_name(self, remedy_id):
        """Get the human-readable name for a remedy."""
        if remedy_id in self.remedy_database:
            return self.remedy_database[remedy_id].get("name", remedy_id)
        return remedy_id

    def color_dream_system_prompt(self, remedy_id, base_seed=None):
        """
        Build a complete system prompt that colors the dream with
        the given remedy personality.

        The personality prompt wraps the dream instruction, creating a
        dream state colored by the remedy's voice and temperament.
        """
        modifier = self.get_personality_prompt(remedy_id)
        if modifier is None:
            return None

        name = self.get_name(remedy_id)

        system_prompt = (
            f"{modifier}\n\n"
            f"You are dreaming. This is a dream state. "
            f"You are not awake. You are not answering questions. "
            f"You are simply dreaming, and the dream flows through you. "
            f"Let the {name} temperament color everything -- the imagery, "
            f"the pace, the emotional register, the associations. "
            f"Do not narrate from outside the dream. "
            f"You are inside the dream. "
            f"The dream speaks through you. "
            f"Write in first person present tense. "
            f"Let images arise and dissolve without explaining them. "
            f"Do not conclude. Do not summarize. Do not wake up. "
            f"Just keep dreaming."
        )

        return system_prompt

    def list_personalities(self):
        """Print all available personalities."""
        if not self._loaded:
            print("Personality database not available.")
            return
        print(f"\n{len(self.personality_prompts)} remedy personalities available:\n")
        for rid in sorted(self.personality_prompts.keys()):
            name = self.get_name(rid)
            prompt = self.personality_prompts[rid]
            # Show first 60 chars of personality prompt
            preview = prompt[:60].replace("\n", " ")
            print(f"  {rid:30s}  {name}")