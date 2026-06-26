import os
import json
import traceback
import tempfile
import gradio as gr
from gtts import gTTS
from dotenv import load_dotenv
from google import genai

# ─── Load environment ───────────────────────────────────────────
load_dotenv()

API_KEY = os.environ.get("GOOGLE_API_KEY", "")
if not API_KEY:
    print("=" * 60)
    print("  WARNING: GOOGLE_API_KEY not set!")
    print("  Get a free key at: https://aistudio.google.com/apikey")
    print("  Then add it to your .env file")
    print("=" * 60)

# Create the Gemini client
client = genai.Client(api_key=API_KEY)

# ─── Load Q&A dataset ───────────────────────────────────────────
def load_questions():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "questions.json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

QUESTIONS = load_questions()

# ─── Gemini helpers ──────────────────────────────────────────────
MODEL_NAME = "gemini-2.5-flash"


def gemini_chat(messages):
    """Send messages to Gemini and return the text response."""
    system_instruction = ""
    contents = []

    for msg in messages:
        if msg["role"] == "system":
            system_instruction = msg["content"]
        elif msg["role"] == "user":
            contents.append({"role": "user", "parts": [{"text": msg["content"]}]})
        elif msg["role"] == "assistant":
            contents.append({"role": "model", "parts": [{"text": msg["content"]}]})

    if not contents:
        return '{"spoken_response": "No input received.", "action": "continue"}'

    config = {}
    if system_instruction:
        config["system_instruction"] = system_instruction

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=contents,
        config=config,
    )
    return response.text


def gemini_transcribe(audio_path):
    """Use Gemini to transcribe audio."""
    with open(audio_path, "rb") as f:
        audio_data = f.read()

    # Auto-detect mime type from file extension
    ext = os.path.splitext(audio_path)[1].lower()
    mime_map = {
        ".wav": "audio/wav",
        ".mp3": "audio/mp3",
        ".webm": "audio/webm",
        ".ogg": "audio/ogg",
        ".m4a": "audio/mp4",
        ".flac": "audio/flac",
    }
    mime_type = mime_map.get(ext, "audio/wav")
    print(f"[STT] File: {audio_path}, Size: {len(audio_data)} bytes, MIME: {mime_type}")

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=[
            {
                "parts": [
                    {"text": "Transcribe the following audio exactly as spoken. "
                             "Return ONLY the raw transcription text. No quotes, no labels, no markdown."},
                    {"inline_data": {"mime_type": mime_type, "data": audio_data}},
                ]
            }
        ],
    )
    result = response.text.strip()
    print(f"[STT] Transcription: '{result}'")
    return result


def clean_json(raw: str) -> str:
    """Strip markdown code fences that Gemini sometimes adds."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text[3:]
    if text.endswith("```"):
        text = text[: text.rfind("```")].strip()
    # Also strip "json" language tag if present
    if text.startswith("json"):
        text = text[4:].strip()
    return text


# ─── System prompt ───────────────────────────────────────────────
def build_system_prompt(lang_code):
    names = {"en": "English", "hi": "Hindi", "de": "German"}
    lang = names.get(lang_code, "English")
    return (
        f"You are an expert Software Engineering Interviewer conducting a realistic mock interview.\n"
        f"You MUST speak strictly in {lang}.\n\n"
        "YOUR BEHAVIOR:\n"
        "- Be warm, professional, and conversational — like a real senior engineer interviewing someone.\n"
        "- Keep your responses concise (2-4 sentences max).\n\n"
        "EVALUATION RULES:\n"
        "1. You will receive the CURRENT QUESTION and its IDEAL REFERENCE ANSWER as hidden context.\n"
        "2. Compare the candidate's answer against the reference.\n"
        "3. If the answer is STRONG (covers key points) → acknowledge what was good, set action to 'next_question'.\n"
        "4. If the answer is PARTIALLY CORRECT → point out what was good, then ask a targeted follow-up to guide them toward the missing concepts. Do NOT reveal the full ideal answer.\n"
        "5. If the answer is WRONG or VERY WEAK → gently correct the misconception, give a brief hint about the right direction (e.g., 'Think about how X relates to Y'), and let them try again. Set action to 'continue'.\n"
        "6. NEVER read out or directly quote the ideal reference answer.\n\n"
        "OUTPUT FORMAT:\n"
        'You MUST respond with ONLY valid JSON (no markdown, no code blocks):\n'
        '{"spoken_response": "your spoken reply here", "action": "continue" | "next_question"}\n'
    )


LANG_MAP = {"English": "en", "Hindi": "hi", "German": "de"}

# ─── TTS via gTTS — save into a Gradio-allowed temp dir ──────────
def tts(text: str, lang_code: str) -> str | None:
    try:
        tts_lang = {"en": "en", "hi": "hi", "de": "de"}.get(lang_code, "en")
        tmp_dir = tempfile.gettempdir()
        out_path = os.path.join(tmp_dir, "interview_tts_output.mp3")
        gTTS(text=text, lang=tts_lang, slow=False).save(out_path)
        return out_path
    except Exception as e:
        print(f"TTS Error: {e}")
        return None


# ═══════════════════════════════════════════════════════════════════
#  HANDLERS
# ═══════════════════════════════════════════════════════════════════

def start_interview(language):
    lang_code = LANG_MAP.get(language, "en")
    first_q = QUESTIONS[0]["question"]
    intro = f"Welcome to your mock interview! Let's begin. {first_q}"

    audio_path = tts(intro, lang_code)

    state = {
        "idx": 0,
        "lang": lang_code,
        "messages": [
            {"role": "system", "content": build_system_prompt(lang_code)},
            {"role": "assistant", "content": json.dumps({"spoken_response": intro, "action": "continue"})},
        ],
    }
    history = [{"role": "assistant", "content": intro}]
    return history, state, audio_path


def submit_answer(audio_path, text_answer, state, history, language):
    print(f"\n[SUBMIT] audio_path={audio_path}, text_answer='{text_answer}', language={language}")

    if not API_KEY:
        gr.Warning("GOOGLE_API_KEY missing — add it to .env and restart.")
        return None, "", history, state, None

    if not audio_path and not (text_answer and text_answer.strip()):
        gr.Warning("Record or type your answer first, then click Submit.")
        return None, "", history, state, None

    lang_code = LANG_MAP.get(language, "en")
    idx = state.get("idx", 0)
    messages = list(state.get("messages", []))

    # 1. STT (Speech-to-Text) or use typed text
    if audio_path:
        try:
            user_text = gemini_transcribe(audio_path)
            if not user_text:
                user_text = "(inaudible)"
        except Exception as e:
            print(f"STT error:\n{traceback.format_exc()}")
            gr.Warning(f"Transcription failed: {e}")
            return None, "", history, state, None
    else:
        user_text = text_answer.strip()

    print(f"[SUBMIT] User answer: '{user_text}'")
    history = history + [{"role": "user", "content": user_text}]

    # 2. Grounding — inject reference Q&A as hidden context
    if idx < len(QUESTIONS):
        q = QUESTIONS[idx]
        ctx = (
            f"\n\n[SYSTEM CONTEXT]\n"
            f"CURRENT QUESTION: {q['question']}\n"
            f"IDEAL ANSWER: {q['ideal_answer']}"
        )
    else:
        ctx = "\n\n[SYSTEM CONTEXT] Interview over. Thank the candidate."

    messages.append({"role": "user", "content": user_text + ctx})

    # 3. LLM — get interviewer response
    try:
        raw = gemini_chat(messages)
        print(f"[LLM] Raw response: {raw[:200]}")
        cleaned = clean_json(raw)
        parsed = json.loads(cleaned)
        spoken = parsed.get("spoken_response", "Could you repeat that?")
        action = parsed.get("action", "continue")
    except Exception as e:
        print(f"LLM error:\n{traceback.format_exc()}")
        spoken = raw if "raw" in dir() else f"Sorry, I had a processing error. Could you repeat your answer?"
        action = "continue"
        cleaned = json.dumps({"spoken_response": spoken, "action": action})

    # Move to next question if LLM says so
    if action == "next_question":
        idx += 1
        state["idx"] = idx
        if idx < len(QUESTIONS):
            spoken += f" Next question: {QUESTIONS[idx]['question']}"

    messages.append({"role": "assistant", "content": cleaned})
    state["messages"] = messages

    history = history + [{"role": "assistant", "content": spoken}]

    # 4. TTS — convert response to speech
    audio_out = tts(spoken, lang_code)
    print(f"[SUBMIT] Done. action={action}, idx={idx}")

    return None, "", history, state, audio_out


def generate_feedback(state, language):
    if not API_KEY:
        return "⚠ GOOGLE_API_KEY missing."
    msgs = state.get("messages", [])
    if len(msgs) < 3:
        gr.Warning("Answer at least one question before requesting feedback.")
        return ""

    lines = []
    for m in msgs:
        if m["role"] == "user":
            lines.append("Candidate: " + m["content"].split("\n\n[SYSTEM CONTEXT")[0])
        elif m["role"] == "assistant":
            try:
                p = json.loads(m["content"])
                lines.append("Interviewer: " + p.get("spoken_response", ""))
            except Exception:
                pass
    transcript = "\n".join(lines)

    prompt_msgs = [
        {"role": "system", "content": (
            "Evaluate this interview transcript. Return ONLY valid JSON:\n"
            '{"overall_score": <1-10>, "strengths": [...], '
            '"areas_for_improvement": [...], "detailed_summary": "..."}'
        )},
        {"role": "user", "content": transcript},
    ]

    try:
        raw = gemini_chat(prompt_msgs)
        fb = json.loads(clean_json(raw))
        md = f"## 📋 Interview Feedback\n\n**Overall Score: {fb.get('overall_score', '?')}/10**\n\n"
        md += "### ✅ Strengths\n" + "".join(f"- {s}\n" for s in fb.get("strengths", []))
        md += "\n### 🔧 Areas for Improvement\n" + "".join(f"- {w}\n" for w in fb.get("areas_for_improvement", []))
        md += f"\n### 📝 Summary\n{fb.get('detailed_summary', '')}"
        return md
    except Exception as e:
        return f"⚠ Feedback error: {e}"


# ═══════════════════════════════════════════════════════════════════
#  GRADIO UI
# ═══════════════════════════════════════════════════════════════════

with gr.Blocks(title="Voice Interview Agent") as demo:

    gr.Markdown("# 🎤 Voice Interview Practice Agent")
    gr.Markdown("Practice your software engineering interview with a **100% free** AI stack — Google Gemini + gTTS.")

    session_state = gr.State({"idx": 0, "lang": "en", "messages": []})

    with gr.Row():
        with gr.Column(scale=1):
            lang_dd = gr.Dropdown(["English", "Hindi", "German"], value="English", label="🌐 Language")
            start_btn = gr.Button("▶  Start Interview", variant="primary", size="lg")
            gr.Markdown("---")
            gr.Markdown("### 🎙️ Your Answer")
            mic = gr.Audio(sources=["microphone"], type="filepath", label="Record your answer")
            text_input = gr.Textbox(label="Or type your answer here (if microphone fails)", placeholder="Type your answer...", lines=2)
            send_btn = gr.Button("📤  Submit Answer", variant="secondary", size="lg")
            gr.Markdown("---")
            end_btn = gr.Button("🏁  End & Get Feedback", variant="stop", size="lg")

        with gr.Column(scale=2):
            speaker = gr.Audio(label="🔊 Interviewer Voice", autoplay=True, interactive=False)
            chat = gr.Chatbot(label="💬 Interview Transcript", height=380)
            feedback_md = gr.Markdown(value="")

    # Wire up buttons to handlers
    start_btn.click(start_interview, [lang_dd], [chat, session_state, speaker])
    send_btn.click(submit_answer, [mic, text_input, session_state, chat, lang_dd], [mic, text_input, chat, session_state, speaker])
    end_btn.click(generate_feedback, [session_state, lang_dd], [feedback_md])

if __name__ == "__main__":
    demo.launch(allowed_paths=[tempfile.gettempdir()])
