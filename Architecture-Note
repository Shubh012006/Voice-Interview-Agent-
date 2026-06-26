# Architecture Note — Voice Interview Agent

## Overview

This document explains the engineering decisions behind the Voice Interview Agent — a voice-based mock interview system that listens to a candidate's spoken answers, evaluates them against a reference dataset, conducts natural follow-up questioning, and produces structured feedback. The entire system runs on a **100% free** stack: Google Gemini 2.0 Flash for LLM intelligence and speech-to-text, gTTS for text-to-speech, and Gradio for the web interface.

---

## 1. Retrieval Design: Storing, Chunking, and Matching Reference Q&A

### Storage

The reference Q&A dataset is stored in a flat JSON file (`questions.json`). Each entry is an atomic object containing an `id`, `topic`, `question`, and `ideal_answer`. This format was chosen deliberately:

- **Zero infrastructure** — no database, no vector store, no embeddings pipeline.
- **Easy to update** — a non-technical person can add or edit questions by editing a single JSON file, satisfying the hard requirement of "no code changes to core logic."
- **Version-controllable** — the dataset lives alongside the code in Git.

### Chunking

Each Q&A pair is treated as a single, indivisible chunk. Unlike a knowledge base where long documents must be split into overlapping passages, interview questions are inherently atomic — one question maps to one ideal answer. Splitting them further would destroy semantic coherence.

### Matching: Stateful Sequential Retrieval

Rather than using semantic vector search (e.g., embedding the user's speech and finding the nearest reference via cosine similarity), I use **deterministic state-based retrieval**:

1. The application maintains a `current_question_index` pointer in the session state.
2. Each turn, the system fetches `questions[current_question_index]` and injects **only** that question's ideal answer into the LLM's context.
3. When the LLM judges the candidate's answer as sufficient, it returns `action: "next_question"`, which increments the pointer.

**Why not vector search?** For a structured interview with 10 sequential questions, vector search introduces unnecessary complexity and failure modes:
- **False matches**: If the candidate says something tangentially related to a future question, vector search might pull the wrong reference, breaking the interview flow.
- **Latency**: Embedding generation + vector lookup adds ~100-200ms per turn — unacceptable for a voice agent where every millisecond matters.
- **Overkill**: The interview is inherently sequential. We always know which question is active. An O(1) array index lookup is both faster and more reliable than approximate nearest-neighbor search.

---

## 2. Keeping the LLM Behaving Like an Interviewer

The core challenge is making the LLM act as a natural interviewer — asking follow-ups, guiding weak candidates, staying on track — while having access to the ideal answer without leaking it. I use three interlocking techniques:

### a) Structured System Prompt with Explicit Behavior Rules

The system prompt defines three distinct evaluation paths:
- **Strong answer** → acknowledge, move to next question.
- **Partially correct** → highlight what was good, ask a targeted follow-up toward the missing concept.
- **Wrong/very weak** → gently correct the misconception, give a directional hint (e.g., "Think about how X relates to Y"), let them retry.

This three-tier approach ensures the LLM doesn't just binary pass/fail — it *coaches*, which is what a real interviewer does.

### b) Hidden Grounding Context

The ideal reference answer is injected as a `[SYSTEM CONTEXT]` block appended to the user's message. The LLM is explicitly instructed to use this only for internal evaluation and to **never quote or read out the ideal answer**. By separating the "knowledge source" from the "spoken output," the LLM can ground its judgement without accidentally revealing answers.

### c) Forced JSON Output Structure

The LLM must respond in JSON: `{"spoken_response": "...", "action": "continue" | "next_question"}`. This constraint serves two purposes:
1. **Separation of concerns** — the LLM's internal decision (`action`) is separated from its spoken text, preventing it from mixing evaluation reasoning into its dialogue.
2. **Deterministic state transitions** — the `action` field drives the state machine cleanly. There is no ambiguity about whether to advance the question pointer.

---

## 3. Latency Analysis

In a voice agent, latency directly impacts the user experience. Our pipeline has four sequential stages:

```
User speaks → [STT] → [LLM] → [TTS] → User hears
```

### Where Time Is Spent

| Stage | Provider | Typical Latency | Bottleneck? |
|-------|----------|----------------|-------------|
| **STT** | Gemini audio upload + transcription | ~1.5-3s | Yes — file upload is the main cost |
| **LLM** | Gemini 2.0 Flash | ~0.5-1.5s | Moderate — Flash is fast |
| **TTS** | gTTS (Google Translate) | ~0.5-1s | Minor — simple HTTP request |
| **Total** | | ~2.5-5.5s | |

### How I Would Reduce Latency in Production

1. **Streaming STT via WebSockets**: Instead of recording a full audio file and uploading it, stream audio chunks in real-time to a streaming STT provider (e.g., Deepgram, Google Cloud Speech Streaming). This eliminates the file-upload bottleneck and lets transcription happen *while the user is still speaking*.

2. **LLM → TTS Token Streaming**: Instead of waiting for the LLM to finish generating the full JSON response, I would stream tokens out of the model. As soon as a complete sentence is detected (by watching for punctuation), dispatch that sentence to TTS immediately and start playing audio while the LLM continues generating. This technique ("sentence-level pipelining") can cut perceived latency by 50-70%.

3. **Replace gTTS with a Streaming TTS Engine**: gTTS is synchronous (generate full MP3 → play). A production system would use a streaming TTS provider (e.g., ElevenLabs, Azure Neural TTS) that returns audio chunks progressively, enabling playback to start before the full audio is generated.

4. **Connection Pooling and Keep-Alive**: Reuse HTTP/gRPC connections to API providers across turns to eliminate repeated TLS handshakes (~100-200ms savings per call).

5. **Edge Deployment**: Run the backend on servers geographically close to both the user and the API providers to minimize network round-trip time.

---

## Summary

The architecture prioritizes **simplicity, reliability, and correctness** over premature optimization. The deterministic state-based retrieval ensures the right reference is always used. The structured prompt with three evaluation tiers creates realistic interviewer behavior. And the clear latency analysis shows a concrete path from prototype to production-grade voice agent.
