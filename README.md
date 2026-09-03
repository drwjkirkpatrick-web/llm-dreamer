# LLM Dreamer

A harness for letting a small local LLM **lucid dream** for a configurable duration or overnight. The dream state is recorded for review and research with **zero impact on the LLM** -- no weight changes, no fine-tuning, purely inference-time generation in a self-feeding loop.

## What It Does

The harness starts a dedicated llama-server, gives the LLM a dream seed prompt, and lets it generate ongoing prose in a self-feeding loop. The model's own output becomes its next input, creating a continuous dream stream. A sliding context window maintains dream continuity without overflowing the model's context. The entire dream is recorded to timestamped files for later study.

The dream follows a **biologically-inspired sleep cycle architecture**: NREM phases produce longer, calmer passages at lower temperature, while REM phases produce vivid, chaotic bursts at higher temperature. This mirrors human sleep architecture where deep sleep consolidates and REM dreaming explores.

## Architecture

```
llm-dreamer/
├── dream_harness.py       Main loop: seed -> generate -> feed-back -> record
├── dream_config.py        All tunable parameters
├── repetition_guard.py    Detect repetition attractors, inject perturbations
├── personality_color.py   Remedy personality system-prompt wrapper (100+ remedies)
├── limbic_bridge.py       Hermes limbic system: emotional feedback loop
├── dream_recorder.py      Timestamped session logs, metadata, dream journal
├── start_dream.sh         Launch harness for overnight run
├── stop_dream.sh          Graceful stop
├── dreams/                Output directory (dream transcripts)
└── README.md
```

## Key Features

### Sleep Cycle Architecture

The dream cycles through four phases that mimic biological sleep:

| Phase | Duration | Temp | Behavior |
|-------|----------|------|----------|
| NREM-1 | 5 min | 0.40 | Light sleep onset, short passages |
| NREM-2 | 10 min | 0.50 | Deeper, more flowing text |
| NREM-3 | 8 min | 0.35 | Slow-wave, longest passages, consolidation-like |
| REM | 7 min | 1.20 | Vivid dreaming, short chaotic bursts |

One full cycle is ~30 minutes. The harness loops cycles until the duration expires or it is manually stopped.

### Anti-Convergence (Repetition Guard)

Research shows autonomous LLM loops collapse to generic "elevator music" attractors (Hintze et al., *Patterns*, 2025). The repetition guard monitors generated text for n-gram repetition loops and perturbs gently when detected:

1. **Temperature spike** -- temporarily raise temperature to break the attractor
2. **Dream turn** -- inject a scene-transition phrase ("And then the scene shifted...")
3. **Window shift** -- drop the oldest 25% of context to change what the model sees
4. **Reseed** -- inject a fresh dream seed for a hard reset

Perturbations rotate through these strategies so no single approach dominates.

### Remedy Personality Coloring

Any of the 100+ Hermes remedy personalities can color the dream. The personality wraps the system prompt, giving the dream a distinct voice, imagery, and emotional register.

Standout personalities for dreaming:

| Remedy | Emoji | Dream Quality |
|--------|-------|---------------|
| Nux Moschata | fog | Dreamy, stupefied, drift-friendly |
| Agaricus Muscarius | mushroom | Delirious, ecstatic, chaotic innovation |
| Sulphur | crystal-ball | Visionary, theoretical, worldbuilding |
| Passiflora Incarnata | leaf | Calming, sleep-weaving, soothing |
| Valeriana Officinalis | dizzy | Jittery, twitching, vivid visionary |

```bash
# Dream colored by Agaricus (chaotic, delirious dreaming)
python3 dream_harness.py --duration 480 --personality agaricus_muscarius

# List all 100+ personalities
python3 dream_harness.py --list-personalities
```

### Limbic Affective Steering

The harness wires in the [Hermes limbic system](../limbic-hermes/) for an emotional feedback loop:

1. Each dream burst is appraised for emotional content (valence, arousal, dominance)
2. The limbic system's VAD state evolves across the dream
3. The affective posture is injected back into the system prompt, nudging subsequent generation
4. Sleep phase transitions and perturbations register as limbic events

This creates an emotional arc: eerie dream content lowers valence and raises arousal, which makes the system prompt urge more vivid, darker imagery, which generates more eerie content. The dream develops an emotional trajectory rather than remaining affectively flat.

The limbic system uses the same remedy temperament profile as the personality coloring, so the emotional baseline matches the dream's personality. Nux Moschata starts dreamy and low-arousal; Agaricus starts ecstatic and high-arousal.

Disable with `--no-limbic` if the limbic system is not installed.

## Usage

### Quick Start

```bash
cd ~/projects/llm-dreamer

# 8-hour overnight dream, colored by Nux Moschata
./start_dream.sh --duration 480 --personality nux_moschata

# 30-minute uncolored dream
./start_dream.sh --duration 30

# Until manually stopped (Ctrl+C)
./start_dream.sh --personality sulphur

# Stop a running dream
./stop_dream.sh
```

### All Options

```
python3 dream_harness.py [OPTIONS]

  --duration MINUTES        Dream duration (default: until stopped)
  --personality REMEDY_ID   Color dream with a remedy personality
  --seed INDEX              Use specific dream seed (0-11)
  --no-limbic               Disable limbic affective steering
  --external-server         Use an already-running llama-server
  --server-port PORT        Port for external server (default: 8080)
  --cycles N                Run N full sleep cycles then stop
  --list-personalities      List all remedy personalities and exit
  --verbose                 Debug logging
```

### Using an External Server

If you already have llama-server running (e.g., the Hermes transmission stack on :8080), the harness can use it instead of starting its own:

```bash
python3 dream_harness.py --duration 120 --external-server --server-port 8080
```

Note: the external server must have a model loaded and be serving `/v1/chat/completions`.

## Output

Each dream session creates a directory under `dreams/`:

```
dreams/
  2026-09-03_161342_nux-moschata/
    dream_transcript.md      Full dream text, human-readable
    dream_metadata.json      Session metadata (duration, tokens, stats)
    dream_cycles.json        Per-cycle statistics
```

The transcript is a markdown file with the dream seed, each burst annotated with cycle/phase/temperature, perturbation events noted inline, and a footer with summary statistics.

The metadata JSON includes start/end times, total tokens, burst count, perturbation count, and per-cycle records for quantitative analysis.

## Research Background

This project synthesizes findings from several research threads:

- **Heartbeat-Driven Dream Mode** (Su, arXiv 2604.14178, 2026) -- Proposes a Dream Mode where AI disconnects from external input for internal-only thinking: memory consolidation, synthetic experience generation, and autonomous goal setting.
- **Autonomous loop convergence** (Hintze et al., *Patterns*, 2025) -- 700 trajectories of text-image loops ALL collapsed to 12 generic motifs. Without anti-convergence mechanisms, autonomous loops grind to repetitive output.
- **Repetition as fixed-point attractor** (Mishra, 2025) -- LLM repetition loops are stable attractors of the decoding operator. Self-conditioning locks the model into fixed phrases.
- **Sleep-like replay** (Tadros et al., *Nature Comms*, 2022) -- Sleep Replay Consolidation: offline replay with noisy input reduces catastrophic forgetting. This project is inference-only (no weight changes) but draws inspiration from the architecture.
- **Dream report predictability** (Bertolini et al., *Frontiers in Sleep*, 2025) -- LLM perplexity for dream reports is lower than Wikipedia, meaning LLMs naturally generate dream-like text well.

## Hardware

Designed for a Jetson with 8 GB RAM:

- **Model**: hermes3-3b-q5 (Q5_K_M, 2.3 GB)
- **Context**: 32K tokens, Q4 KV cache
- **RAM**: ~5.8 GB free with GUI off
- **GPU**: all layers offloaded (-ngl 99)
- **Flash attention**: enabled

Turn off the GUI before dreaming to free RAM:

```bash
sudo systemctl stop gdm.service
```

Turn it back on after:

```bash
sudo systemctl start gdm.service
```

## Configuration

All parameters are in `dream_config.py`. Key settings:

- `CYCLE_STRUCTURE` -- phase durations, temperatures, token limits
- `WINDOW_TOKENS` -- sliding context window size (default: 4096)
- `NGRAM_REPEAT_THRESHOLD` -- repetition sensitivity (default: 3)
- `DREAM_SEEDS` -- initial dream prompts (12 included, add your own)
- `DREAM_TURN_PHRASES` -- perturbation transition phrases
- `LIMBIC_ENABLED` / `LIMBIC_INTENSITY` -- affective steering control
- `SERVER_PORT` -- dedicated dream server port (default: 8090, avoids conflict with transmission proxy on :8080)

## No Impact on the LLM

The dream has zero effect on the LLM's weights or behavior:

- No fine-tuning, no LoRA, no weight updates
- No data is fed back into training
- The model is loaded fresh for each session
- The dream is a read-only record of what the model generated in a self-feeding loop
- Stopping the harness kills the server; the model is gone

The dream exists only as text files on disk, available for your review and research.

## License

MIT