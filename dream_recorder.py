#!/usr/bin/env python3
"""
dream_recorder.py -- Record dream sessions for review and research.

Every dream session is logged to a timestamped file with metadata.
The dream record has zero impact on the LLM -- it is purely a read-only
transcript for later review.

Output structure:
  dreams/
    2026-09-03_023145_nux-moschata/
      dream_transcript.md        # full dream text, human-readable
      dream_metadata.json        # session metadata
      dream_cycles.json          # per-cycle statistics
"""
import os
import json
import time
from datetime import datetime


class DreamRecorder:
    """Record dream sessions to disk."""

    def __init__(self, dreams_dir, session_id=None, personality=None,
                 model_name=None, duration_minutes=None):
        self.dreams_dir = dreams_dir
        os.makedirs(self.dreams_dir, exist_ok=True)

        self.personality = personality or "none"
        self.model_name = model_name or "unknown"
        self.planned_duration = duration_minutes
        self.start_time = time.time()
        self.start_dt = datetime.now()

        # Generate session ID
        if session_id:
            self.session_id = session_id
        else:
            ts = self.start_dt.strftime("%Y-%m-%d_%H%M%S")
            # Sanitize personality for directory name
            pslug = self.personality.replace("_", "-") if self.personality != "none" else "uncolored"
            self.session_id = f"{ts}_{pslug}"

        self.session_dir = os.path.join(self.dreams_dir, self.session_id)
        os.makedirs(self.session_dir, exist_ok=True)

        self.transcript_path = os.path.join(self.session_dir, "dream_transcript.md")
        self.metadata_path = os.path.join(self.session_dir, "dream_metadata.json")
        self.cycles_path = os.path.join(self.session_dir, "dream_cycles.json")

        self.transcript_lines = []
        self.cycle_records = []
        self.total_tokens = 0
        self.total_bursts = 0

    def open_transcript(self, seed_text, personality_name=None, system_prompt=None):
        """Write the transcript header and opening seed."""
        header = [
            f"# Dream Session: {self.session_id}",
            f"",
            f"**Date:** {self.start_dt.strftime('%Y-%m-%d %H:%M:%S')}",
            f"**Model:** {self.model_name}",
            f"**Personality:** {personality_name or self.personality}",
            f"**Planned Duration:** {self.planned_duration or 'until stopped'} minutes",
            f"",
            f"---",
            f"",
            f"## Dream Seed",
            f"",
            f"> {seed_text}",
            f"",
            f"---",
            f"",
            f"## Dream Transcript",
            f"",
        ]
        self.transcript_lines = header
        self._write_transcript()

    def append_burst(self, text, cycle_num, phase, temperature, tokens):
        """Append a burst of generated dream text to the transcript."""
        self.transcript_lines.append(f"\n### [Cycle {cycle_num} / {phase} | temp={temperature}]")
        self.transcript_lines.append(f"\n{text}\n")
        self.total_tokens += tokens
        self.total_bursts += 1
        self._write_transcript()

    def append_perturbation(self, strategy, description):
        """Note a perturbation event in the transcript."""
        self.transcript_lines.append(
            f"\n*[{description}]*\n"
        )
        self._write_transcript()

    def record_cycle(self, cycle_num, phase, duration_s, bursts, tokens,
                     temperature, perturbations, is_recovering=False):
        """Record statistics for a completed dream cycle."""
        record = {
            "cycle": cycle_num,
            "phase": phase,
            "duration_seconds": round(duration_s, 1),
            "bursts": bursts,
            "tokens_generated": tokens,
            "temperature": temperature,
            "perturbations": perturbations,
            "is_recovering": is_recovering,
            "timestamp": datetime.now().isoformat(),
        }
        self.cycle_records.append(record)

    def close(self, guard_stats=None):
        """Write final metadata and close the session."""
        end_time = time.time()
        duration = end_time - self.start_time

        metadata = {
            "session_id": self.session_id,
            "start_time": datetime.fromtimestamp(self.start_time).isoformat(),
            "end_time": datetime.fromtimestamp(end_time).isoformat(),
            "duration_seconds": round(duration, 1),
            "duration_minutes": round(duration / 60, 2),
            "model": self.model_name,
            "personality": self.personality,
            "planned_duration_minutes": self.planned_duration,
            "total_tokens_generated": self.total_tokens,
            "total_bursts": self.total_bursts,
            "total_cycles": len(self.cycle_records),
            "guard_stats": guard_stats or {},
            "cycle_records": self.cycle_records,
        }

        with open(self.metadata_path, "w") as f:
            json.dump(metadata, f, indent=2)

        with open(self.cycles_path, "w") as f:
            json.dump(self.cycle_records, f, indent=2)

        # Write footer to transcript
        self.transcript_lines.append(f"\n---\n")
        self.transcript_lines.append(f"\n## Dream End\n")
        self.transcript_lines.append(f"\n- Duration: {duration/60:.1f} minutes")
        self.transcript_lines.append(f"- Tokens generated: {self.total_tokens}")
        self.transcript_lines.append(f"- Bursts: {self.total_bursts}")
        self.transcript_lines.append(f"- Cycles: {len(self.cycle_records)}")
        if guard_stats:
            self.transcript_lines.append(
                f"- Perturbations applied: {guard_stats.get('total_perturbations', 0)}"
            )
        self.transcript_lines.append(f"\n*The dreamer wakes.*\n")
        self._write_transcript()

        return metadata

    def _write_transcript(self):
        """Flush transcript to disk."""
        with open(self.transcript_path, "w") as f:
            f.write("\n".join(self.transcript_lines))

    @property
    def path(self):
        return self.session_dir