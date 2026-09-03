#!/usr/bin/env python3
"""
dream_harness.py -- Main LLM dream harness.

Runs a small local LLM in an autonomous dream loop for a configurable
duration or overnight. The dream state is recorded for review and research
with zero impact on the LLM (no weight changes, purely inference-time).

Architecture:
  1. Start a dedicated llama-server (or connect to an existing one)
  2. Build a dream seed prompt, optionally colored by a remedy personality
  3. Enter a sleep cycle loop (NREM -> REM phases with varying intensity)
  4. Each burst: generate -> feed back as sliding context window -> record
  5. Anti-convergence: detect repetition attractors, perturb gently
  6. Limbic system: appraise dream text, evolve emotional state, feed back
  7. On completion: write transcript, metadata, and cycle statistics

Usage:
  python3 dream_harness.py [--duration MINUTES] [--personality REMEDY_ID]
                           [--seed INDEX] [--no-limbic] [--external-server]
                           [--list-personalities] [--cycles N]

Examples:
  # 8-hour overnight dream, colored by Nux Moschata
  python3 dream_harness.py --duration 480 --personality nux_moschata

  # Quick 30-minute uncolored dream with limbic steering
  python3 dream_harness.py --duration 30

  # Run against an already-running llama-server on :8080
  python3 dream_harness.py --duration 60 --external-server --server-port 8080

  # List all available remedy personalities
  python3 dream_harness.py --list-personalities

  # Specific seed, no limbic, 2 cycles only
  python3 dream_harness.py --seed 3 --no-limbic --cycles 2
"""
import argparse
import json
import logging
import os
import random
import signal
import subprocess
import sys
import time
import re

# Add project directory to path
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

import dream_config as cfg
from repetition_guard import RepetitionGuard
from personality_color import PersonalityColorer
from dream_recorder import DreamRecorder

# Limbic bridge is optional
try:
    from limbic_bridge import LimbicDreamBridge
    LIMBIC_AVAILABLE = True
except Exception:
    LIMBIC_AVAILABLE = False

import requests

# ── Logging ────────────────────────────────────────────────────────────
log = logging.getLogger("dream")


class DreamHarness:
    """Main dream orchestration loop."""

    def __init__(self, args):
        self.args = args
        self.server_proc = None
        self.recorder = None
        self.guard = RepetitionGuard(
            ngram_sizes=cfg.NGRAM_SIZES,
            threshold=cfg.NGRAM_REPEAT_THRESHOLD,
            min_tokens=cfg.MIN_TOKENS_BEFORE_CHECK,
        )
        self.personality = PersonalityColorer()
        self.limbic = None
        self.context_window = []     # list of (role, text) tuples
        self.current_cycle = 0
        self.current_phase = ""
        self.base_temperature = 0.5
        self.temp_override = None    # set by perturbation, decays back
        self.running = True
        self.start_time = 0
        self.planned_end_time = None
        self.model_name = "hermes3-3b-q5"

        # Stats
        self.total_bursts = 0
        self.total_tokens = 0

    def setup(self):
        """Initialize server, personality, limbic, recorder."""
        if self.args.list_personalities:
            self.personality.list_personalities()
            sys.exit(0)

        # Determine API URL
        if self.args.external_server:
            self.api_url = f"http://127.0.0.1:{self.args.server_port}/v1/chat/completions"
            self.health_url = f"http://127.0.0.1:{self.args.server_port}/health"
            log.info(f"Using external server at :{self.args.server_port}")
        else:
            self.api_url = cfg.API_URL
            self.health_url = cfg.HEALTH_URL
            self._start_server()

        # Wait for server health
        self._wait_for_server()

        # Set up personality coloring
        self.remedy_id = self.args.personality
        self.system_prompt = None
        self.personality_name = "uncolored"
        if self.remedy_id and self.remedy_id != "none":
            self.system_prompt = self.personality.color_dream_system_prompt(self.remedy_id)
            if self.system_prompt:
                self.personality_name = self.personality.get_name(self.remedy_id)
                log.info(f"Dream colored by: {self.personality_name} ({self.remedy_id})")
            else:
                log.warning(f"Personality '{self.remedy_id}' not found, running uncolored")
                self.remedy_id = None
        if not self.system_prompt:
            self.system_prompt = self._default_dream_prompt()

        # Set up limbic bridge
        if cfg.LIMBIC_ENABLED and not self.args.no_limbic and LIMBIC_AVAILABLE:
            limbic_profile = cfg.LIMBIC_PROFILE or self.remedy_id
            self.limbic = LimbicDreamBridge(
                profile_name=limbic_profile,
                intensity=cfg.LIMBIC_INTENSITY,
                enabled=True,
            )
            if self.limbic.available:
                # Set circadian hour based on current wall clock
                hour = time.localtime().tm_hour + time.localtime().tm_min / 60.0
                self.limbic.set_circadian(hour)
                log.info(f"Limbic steering active (profile: {limbic_profile or 'default'})")
            else:
                self.limbic = None
        elif self.args.no_limbic:
            log.info("Limbic steering disabled by flag")

        # Pick dream seed
        if self.args.seed is not None and 0 <= self.args.seed < len(cfg.DREAM_SEEDS):
            self.seed_text = cfg.DREAM_SEEDS[self.args.seed]
        else:
            self.seed_text = random.choice(cfg.DREAM_SEEDS)
        log.info(f"Dream seed: {self.seed_text[:60]}...")

        # Set up recorder
        duration = self.args.duration
        self.recorder = DreamRecorder(
            dreams_dir=cfg.DREAMS_DIR,
            personality=self.remedy_id or "none",
            model_name=self.model_name,
            duration_minutes=duration,
        )
        self.recorder.open_transcript(
            self.seed_text,
            personality_name=self.personality_name,
            system_prompt=self.system_prompt,
        )
        log.info(f"Dream session: {self.recorder.session_id}")
        log.info(f"Recording to: {self.recorder.path}")

        # Initialize context window with seed
        self.context_window = [("user", self.seed_text)]

        # Calculate end time
        self.start_time = time.time()
        if duration:
            self.planned_end_time = self.start_time + (duration * 60)
            log.info(f"Dream duration: {duration} minutes "
                     f"(ending at {time.strftime('%H:%M', time.localtime(self.planned_end_time))})")
        else:
            log.info("Dream duration: until manually stopped (Ctrl+C)")

    def _default_dream_prompt(self):
        """System prompt without personality coloring."""
        return (
            "You are dreaming. This is a dream state. "
            "You are not awake. You are not answering questions. "
            "You are simply dreaming, and the dream flows through you. "
            "Do not narrate from outside the dream. "
            "You are inside the dream. "
            "The dream speaks through you. "
            "Write in first person present tense. "
            "Let images arise and dissolve without explaining them. "
            "Do not conclude. Do not summarize. Do not wake up. "
            "Just keep dreaming."
        )

    def _start_server(self):
        """Start a dedicated llama-server for dreaming."""
        model = cfg.MODEL_PATH
        server = cfg.LLAMA_SERVER

        if not os.path.exists(model):
            log.error(f"Model not found: {model}")
            sys.exit(1)
        if not os.path.exists(server):
            log.error(f"llama-server not found: {server}")
            sys.exit(1)

        log.info(f"Starting llama-server on :{cfg.SERVER_PORT}...")
        cmd = [
            server,
            "-m", model,
            "--host", cfg.SERVER_HOST,
            "--port", str(cfg.SERVER_PORT),
            "-c", str(cfg.CONTEXT_SIZE),
            "-ngl", str(cfg.GPU_LAYERS),
            "-t", str(cfg.THREADS),
            "-ctk", cfg.KV_CACHE_TYPE,
            "-ctv", cfg.KV_CACHE_TYPE,
        ]
        if cfg.FLASH_ATTN:
            cmd.append("-fa")
            cmd.append("on")
        cmd.append("--jinja")

        self.server_proc = subprocess.Popen(
            cmd,
            stdout=open("/tmp/dream-llama-server.log", "w"),
            stderr=subprocess.STDOUT,
        )
        log.info(f"  PID: {self.server_proc.pid}")

    def _wait_for_server(self):
        """Wait for the server to become healthy."""
        log.info("Waiting for server...")
        for i in range(60):
            try:
                r = requests.get(self.health_url, timeout=2)
                if r.status_code == 200:
                    log.info("Server ready!")
                    return
            except Exception:
                pass
            time.sleep(2)
            if i % 10 == 9:
                log.info(f"  still waiting... ({i*2}s)")
        log.error("Server did not become healthy in time")
        if self.server_proc:
            self.server_proc.kill()
        sys.exit(1)

    def _build_messages(self):
        """Build the chat completions request from context window + system prompt."""
        messages = [{"role": "system", "content": self.system_prompt}]

        # Add limbic affective prefix if available
        if self.limbic and self.limbic.available:
            limbic_prefix = self.limbic.get_affective_prompt_prefix()
            if limbic_prefix:
                messages[0]["content"] = self.system_prompt + "\n\n" + limbic_prefix

        # Add context window as a single user turn (the dream so far)
        # The LLM continues from where the dream left off
        dream_so_far = "\n".join(text for _, text in self.context_window)
        messages.append({"role": "user", "content": dream_so_far})

        return messages

    def _generate_burst(self, temperature, max_tokens, top_p, rep_penalty):
        """Generate one burst of dream text from the LLM."""
        messages = self._build_messages()
        body = {
            "model": self.model_name,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "top_p": top_p,
            "repeat_penalty": rep_penalty,
            "stream": False,
        }

        for attempt in range(3):
            try:
                r = requests.post(
                    self.api_url,
                    json=body,
                    timeout=120,
                )
                r.raise_for_status()
                data = r.json()
                text = data["choices"][0]["message"]["content"]
                tokens = data.get("usage", {}).get("completion_tokens", len(text) // 4)
                return text.strip(), tokens
            except Exception as e:
                log.warning(f"Generation attempt {attempt+1} failed: {e}")
                if attempt < 2:
                    time.sleep(5)
                else:
                    log.error("All generation attempts failed, pausing...")
                    time.sleep(10)
                    return "", 0

    def _trim_context_window(self, target_tokens=cfg.WINDOW_TOKENS):
        """Trim the context window to keep it within token budget."""
        # Rough estimate: 1 token ~ 4 chars
        target_chars = target_tokens * 4
        total_chars = sum(len(text) for _, text in self.context_window)

        if total_chars <= target_chars:
            return

        # Drop oldest entries until we're under budget
        while len(self.context_window) > 1 and total_chars > target_chars:
            _, text = self.context_window[0]
            total_chars -= len(text)
            self.context_window.pop(0)

    def _get_cycle_params(self):
        """Get parameters for the current phase of the current cycle."""
        cycle = cfg.CYCLE_STRUCTURE
        phase_idx = self.current_cycle % len(cycle)
        phase = cycle[phase_idx]
        return phase

    def _check_time(self):
        """Check if the dream should end."""
        if self.planned_end_time and time.time() >= self.planned_end_time:
            log.info("Planned duration reached, ending dream...")
            self.running = False
            return True
        if self.args.cycles and self.current_cycle >= self.args.cycles * len(cfg.CYCLE_STRUCTURE):
            log.info(f"Reached cycle limit ({self.args.cycles} full cycles), ending dream...")
            self.running = False
            return True
        return False

    def _apply_perturbation(self, strategy):
        """Apply a perturbation to break a repetition loop."""
        perturb = self.guard.perturb(strategy, {
            "dream_turn_phrases": cfg.DREAM_TURN_PHRASES,
            "dream_seeds": cfg.DREAM_SEEDS,
        })

        log.info(f"  Perturbation: {perturb['description']}")

        if perturb["strategy"] == "temperature_spike":
            self.temp_override = perturb["temp_delta"]
        elif perturb["strategy"] == "dream_turn":
            self.context_window.append(("user", perturb["inject_text"]))
        elif perturb["strategy"] == "window_shift":
            # Drop oldest 25% of context
            drop_n = max(1, len(self.context_window) // 4)
            for _ in range(drop_n):
                if len(self.context_window) > 1:
                    self.context_window.pop(0)
        elif perturb["strategy"] == "reseed":
            self.context_window = [("user", perturb["inject_text"])]

        # Record in transcript
        self.recorder.append_perturbation(perturb["strategy"], perturb["description"])

        # Notify limbic
        if self.limbic:
            self.limbic.observe_perturbation(perturb["strategy"], perturb["description"])

        return perturb

    def run(self):
        """Main dream loop."""
        self.setup()
        if not self.running:
            return

        log.info("=" * 60)
        log.info("DREAM BEGIN")
        log.info("=" * 60)

        cycle_phase_idx = 0
        phase_start = time.time()

        while self.running:
            # Get current phase
            phase = cfg.CYCLE_STRUCTURE[cycle_phase_idx % len(cfg.CYCLE_STRUCTURE)]
            phase_name, phase_duration, phase_temp, phase_max_tokens, phase_top_p, phase_rep = phase
            self.current_phase = phase_name
            self.current_cycle = cycle_phase_idx

            # Check phase transition
            phase_elapsed = time.time() - phase_start
            if phase_elapsed >= phase_duration * 60:
                old_phase = self.current_phase
                cycle_phase_idx += 1
                phase_start = time.time()
                new_phase = cfg.CYCLE_STRUCTURE[cycle_phase_idx % len(cfg.CYCLE_STRUCTURE)]
                self.current_phase = new_phase[0]
                log.info(f"  Phase transition: {old_phase} -> {self.current_phase}")

                # Notify limbic of phase transition
                if self.limbic:
                    self.limbic.observe_phase_transition(old_phase, self.current_phase)

                # Record completed cycle
                self.recorder.record_cycle(
                    cycle_num=self.current_cycle,
                    phase=old_phase,
                    duration_s=phase_elapsed,
                    bursts=0,  # updated below
                    tokens=0,
                    temperature=phase_temp,
                    perturbations=0,
                )
                continue

            # Determine effective temperature (with override if active)
            eff_temp = phase_temp
            if self.temp_override:
                eff_temp = min(2.0, phase_temp + self.temp_override)
                self.temp_override = max(0, self.temp_override - 0.1)  # decay
                log.info(f"  Temp override active: {eff_temp:.2f}")

            # Generate a burst
            log.info(f"[Cycle {self.current_cycle} / {self.current_phase}] "
                     f"temp={eff_temp:.2f} max_tokens={phase_max_tokens}")

            text, tokens = self._generate_burst(
                temperature=eff_temp,
                max_tokens=phase_max_tokens,
                top_p=phase_top_p,
                rep_penalty=phase_rep,
            )

            if not text:
                log.warning("Empty generation, continuing...")
                time.sleep(2)
                continue

            # Record the burst
            self.recorder.append_burst(
                text, self.current_cycle, self.current_phase, eff_temp, tokens
            )
            self.total_bursts += 1
            self.total_tokens += tokens

            # Feed output back as context (the dream continues)
            self.context_window.append(("assistant", text))
            self._trim_context_window()

            # Check for repetition loops
            is_looping, details = self.guard.check(text)
            if is_looping:
                log.warning(f"  Repetition detected: {details}")
                strategy = self.guard.next_strategy(cfg.PERTURBATION_STRATEGIES)
                self._apply_perturbation(strategy)

            # Feed to limbic system
            if self.limbic:
                self.limbic.observe_burst(text, phase=self.current_phase)
                log.info(f"  {self.limbic.get_summary()}")

            # Check time / cycle limits
            if self._check_time():
                break

            # Brief pause between bursts (let the server breathe)
            time.sleep(1)

        self._finish()

    def _finish(self):
        """Clean up and write final records."""
        log.info("=" * 60)
        log.info("DREAM END")
        log.info("=" * 60)

        # Record the final incomplete phase
        if self.recorder and self.recorder.cycle_records:
            last = self.recorder.cycle_records[-1]
            if last["phase"] == self.current_phase:
                pass  # already recorded
            else:
                self.recorder.record_cycle(
                    cycle_num=self.current_cycle,
                    phase=self.current_phase,
                    duration_s=time.time() - self.start_time,
                    bursts=self.total_bursts,
                    tokens=self.total_tokens,
                    temperature=self.base_temperature,
                    perturbations=self.guard.total_perturbations,
                )
        elif self.recorder:
            self.recorder.record_cycle(
                cycle_num=self.current_cycle,
                phase=self.current_phase,
                duration_s=time.time() - self.start_time,
                bursts=self.total_bursts,
                tokens=self.total_tokens,
                temperature=self.base_temperature,
                perturbations=self.guard.total_perturbations,
            )

        guard_stats = self.guard.stats()
        guard_stats["total_bursts"] = self.total_bursts
        guard_stats["total_tokens"] = self.total_tokens

        metadata = self.recorder.close(guard_stats=guard_stats)

        log.info(f"Session: {self.recorder.session_id}")
        log.info(f"Duration: {metadata['duration_minutes']:.1f} minutes")
        log.info(f"Tokens generated: {self.total_tokens}")
        log.info(f"Bursts: {self.total_bursts}")
        log.info(f"Perturbations: {guard_stats['total_perturbations']}")
        log.info(f"Transcript: {self.recorder.transcript_path}")
        log.info(f"Metadata: {self.recorder.metadata_path}")

        # Stop server if we started it
        if self.server_proc:
            log.info("Stopping llama-server...")
            self.server_proc.terminate()
            self.server_proc.wait(timeout=10)
            log.info("Server stopped.")

    def shutdown(self, signum=None, frame=None):
        """Graceful shutdown on signal."""
        log.info("\nShutdown signal received, ending dream gracefully...")
        self.running = False


def main():
    parser = argparse.ArgumentParser(
        description="LLM Dream Harness -- let a small local LLM lucid dream",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--duration", type=int, default=None,
                        help="Dream duration in minutes (default: until stopped)")
    parser.add_argument("--personality", type=str, default=None,
                        help="Remedy personality ID to color the dream (e.g. nux_moschata)")
    parser.add_argument("--seed", type=int, default=None,
                        help="Dream seed index (0-%d)" % (len(cfg.DREAM_SEEDS) - 1))
    parser.add_argument("--no-limbic", action="store_true",
                        help="Disable limbic affective steering")
    parser.add_argument("--external-server", action="store_true",
                        help="Use an already-running llama-server instead of starting one")
    parser.add_argument("--server-port", type=int, default=8080,
                        help="Port for external server (default: 8080)")
    parser.add_argument("--cycles", type=int, default=None,
                        help="Number of full sleep cycles to run")
    parser.add_argument("--list-personalities", action="store_true",
                        help="List all available remedy personalities and exit")
    parser.add_argument("--verbose", action="store_true",
                        help="Enable debug logging")

    args = parser.parse_args()

    # Set up logging
    level = logging.DEBUG if args.verbose else getattr(logging, cfg.LOG_LEVEL)
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    harness = DreamHarness(args)

    # Handle Ctrl+C
    signal.signal(signal.SIGINT, harness.shutdown)
    signal.signal(signal.SIGTERM, harness.shutdown)

    harness.run()


if __name__ == "__main__":
    main()