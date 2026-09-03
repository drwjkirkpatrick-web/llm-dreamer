#!/usr/bin/env python3
"""
dream_config.py -- Configuration for the LLM Dream harness.

All tunable parameters in one place. Override via environment variables
or pass a custom config dict to DreamHarness.
"""
import os

# ── Model / Server ──────────────────────────────────────────────────────
MODEL_PATH = os.environ.get(
    "DREAM_MODEL",
    os.path.expanduser("~/models/hermes3-3b-q5_k_m.gguf"),
)
LLAMA_SERVER = os.environ.get(
    "DREAM_LLAMA_SERVER",
    os.path.expanduser("~/llama.cpp/build/bin/llama-server"),
)
SERVER_HOST = "127.0.0.1"
SERVER_PORT = 8090           # dedicated port for dream server (avoid conflict with :8080)
API_URL = f"http://{SERVER_HOST}:{SERVER_PORT}/v1/chat/completions"
HEALTH_URL = f"http://{SERVER_HOST}:{SERVER_PORT}/health"
CONTEXT_SIZE = 32768          # 32K context for dream window
GPU_LAYERS = 99
THREADS = 6
KV_CACHE_TYPE = "q4_0"        # quantized KV cache to save RAM
FLASH_ATTN = True

# ── Dream Schedule ─────────────────────────────────────────────────────
# Cycle structure mimics biological sleep architecture.
# A full sleep cycle is ~90 minutes in humans: NREM (~70 min) -> REM (~20 min).
# We compress this but keep the ratio.

CYCLE_STRUCTURE = [
    # (phase_name, duration_minutes, temperature, max_tokens_per_burst, top_p, rep_penalty)
    # NREM: low temp, long flowing passages, consolidation-like
    ("NREM-1",  5, 0.40, 512, 0.85, 1.05),   # light sleep onset
    ("NREM-2", 10, 0.50, 768, 0.88, 1.08),   # deeper, more text
    ("NREM-3",  8, 0.35, 1024, 0.82, 1.10),  # slow-wave, longest passages
    # REM: high temp, vivid bursts, creative chaos
    ("REM",    7, 1.20, 256, 0.95, 1.02),    # vivid dreaming
]

# How many full cycles to run. None = until duration expires or manual stop.
MAX_CYCLES = None

# Default dream duration in minutes. None = run until manually stopped.
# Override with --duration flag.
DEFAULT_DURATION_MINUTES = None

# ── Sliding Context Window ─────────────────────────────────────────────
# The dream feeds its own output back as input. We keep a sliding window
# of recent generated text to maintain continuity without overflowing context.
WINDOW_TOKENS = 4096          # keep last 4K tokens as context (~16K chars)
SEED_MAX_TOKENS = 512         # initial seed prompt token budget

# ── Anti-Convergence (from Hintze et al. 2025) ────────────────────────
# Autonomous loops collapse to generic attractors. We detect and perturb.

# N-gram repetition detection
NGRAM_SIZES = [4, 6, 8]              # check 4-gram, 6-gram, 8-gram repetition
NGRAM_REPEAT_THRESHOLD = 3           # if any n-gram appears >= 3 times, perturb
MIN_TOKENS_BEFORE_CHECK = 200        # don't check until we have enough text

# Perturbation strategies (tried in order)
PERTURBATION_STRATEGIES = [
    "temperature_spike",     # temporarily raise temp by +0.3
    "dream_turn",            # inject a dream-transition phrase
    "window_shift",          # drop oldest 25% of context window
    "reseed",                # inject a fresh dream seed
]

# Dream turn phrases for perturbation (inject as if the dream "shifts")
DREAM_TURN_PHRASES = [
    "And then the scene shifted, and I found myself...",
    "Suddenly everything changed, and I was...",
    "The dream dissolved and reformed, and now I was...",
    "I turned a corner that wasn't there before, and...",
    "The light changed, and with it everything else, and I was...",
    "I fell through the floor and landed in...",
    "Time skipped, like a record jumping, and I was...",
    "The walls became water, and I flowed into...",
    "I closed my dream-eyes and opened them somewhere else entirely...",
    "A door appeared where none had been, and I walked through it into...",
]

# ── Dream Seeds ────────────────────────────────────────────────────────
# Initial prompts that launch the dream. The harness picks one randomly
# or uses the one specified by --seed.
DREAM_SEEDS = [
    "I am falling through a corridor of doors, each one opening onto a different memory. The first door I choose leads to...",
    "I am walking through a forest where the trees are made of words. The words are whispering to each other, and I can almost understand what they say. I stop beneath a tree that seems to be...",
    "I am in a house I have never seen before, but I know every room. The walls are breathing. In the kitchen, I find...",
    "I am standing at the edge of an ocean that is not water but something else, something that moves like thought. I step in and...",
    "I am flying over a city that keeps rebuilding itself, the buildings growing and collapsing like breathing. From above I can see...",
    "I am in a garden where everything grows in reverse, the flowers folding back into buds, the rain rising. I reach out to touch a rose and...",
    "I am walking through a museum of forgotten sounds. Each exhibit is a moment I have lost. I approach the first display and...",
    "I am at a dinner table with people I have never met, but they all know my name. The food is made of questions. I take a bite and...",
    "I am climbing a staircase that spirals inward, each step smaller than the last. At the top there is a mirror, and in the mirror I see...",
    "I am underwater, but I can breathe. The light comes from everywhere and nowhere. A shape moves toward me through the blue, and it is...",
    "I am in a library where the books are alive. They open and close on their own, whispering their stories to each other. I pull one from the shelf and...",
    "I am walking through empty streets at dawn. The city is holding its breath. Every shadow seems to remember something. I turn a corner and find...",
]

# ── Output ─────────────────────────────────────────────────────────────
DREAMS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dreams")

# ── Personality ────────────────────────────────────────────────────────
# Path to the remedy personality system prompt module
PERSONALITY_MODULE_PATH = os.path.expanduser(
    "~/.hermes/skills/remedy_personality_picker/scripts/session_personality.py"
)

# ── Limbic System (Affective Steering) ─────────────────────────────────
# Wire the Hermes limbic system into the dream for emotional feedback.
# The dream text is appraised for sentiment, nudging a VAD state that
# feeds back into the system prompt to color subsequent generation.
LIMBIC_ENABLED = True
LIMBIC_INTENSITY = 0.6          # 0-1, how strongly affect steers the prompt
LIMBIC_PROFILE = None           # None = use same profile as personality; or specify explicitly

# ── Logging ────────────────────────────────────────────────────────────
LOG_LEVEL = "INFO"
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")