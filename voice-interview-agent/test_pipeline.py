"""Test each component of the interview pipeline independently."""
import os
import json
import tempfile
import google.generativeai as genai
from gtts import gTTS
from dotenv import load_dotenv

load_dotenv()
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

MODEL = "gemini-2.5-flash"

print("=" * 50)
print("TEST 1: LLM Chat (text-only)")
print("=" * 50)
try:
    model = genai.GenerativeModel(MODEL)
    resp = model.generate_content("Say 'test passed' in exactly two words.")
    print(f"  PASS: {resp.text.strip()}")
except Exception as e:
    print(f"  FAIL: {e}")

print()
print("=" * 50)
print("TEST 2: TTS (gTTS)")
print("=" * 50)
try:
    tmp = os.path.join(tempfile.gettempdir(), "test_tts.mp3")
    gTTS(text="Hello, this is a test.", lang="en", slow=False).save(tmp)
    size = os.path.getsize(tmp)
    print(f"  PASS: Generated {size} bytes at {tmp}")
except Exception as e:
    print(f"  FAIL: {e}")

print()
print("=" * 50)
print("TEST 3: STT (Gemini audio transcription)")
print("=" * 50)
try:
    # First create a short WAV test file using TTS -> then transcribe it
    test_audio = os.path.join(tempfile.gettempdir(), "test_stt_input.mp3")
    gTTS(text="Vertical scaling means adding more power to an existing machine.", lang="en", slow=False).save(test_audio)
    
    with open(test_audio, "rb") as f:
        audio_data = f.read()
    
    print(f"  Audio file size: {len(audio_data)} bytes")
    print(f"  Trying mime_type: audio/mp3 ...")
    
    model = genai.GenerativeModel(MODEL)
    response = model.generate_content([
        "Transcribe the following audio exactly as spoken. Return ONLY the raw text.",
        {"mime_type": "audio/mp3", "data": audio_data}
    ])
    print(f"  PASS: '{response.text.strip()}'")
except Exception as e:
    print(f"  FAIL: {e}")
    
    # Try with audio/mpeg instead
    print(f"  Retrying with mime_type: audio/mpeg ...")
    try:
        response = model.generate_content([
            "Transcribe the following audio exactly as spoken. Return ONLY the raw text.",
            {"mime_type": "audio/mpeg", "data": audio_data}
        ])
        print(f"  PASS (mpeg): '{response.text.strip()}'")
    except Exception as e2:
        print(f"  FAIL (mpeg too): {e2}")

print()
print("=" * 50)
print("TEST 4: Full JSON interview response")
print("=" * 50)
try:
    system_prompt = (
        "You are an expert interviewer. "
        'Respond ONLY with valid JSON: {"spoken_response": "...", "action": "continue"|"next_question"}'
    )
    model = genai.GenerativeModel(MODEL, system_instruction=system_prompt)
    chat = model.start_chat()
    response = chat.send_message(
        "My answer is: vertical scaling means adding more CPU and RAM to the same server. "
        "\n\n[SYSTEM CONTEXT]\nCURRENT QUESTION: Can you explain the difference between vertical and horizontal scaling?\n"
        "IDEAL ANSWER: Vertical scaling means adding more power to an existing machine. Horizontal means adding more machines."
    )
    raw = response.text.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
    if raw.endswith("```"):
        raw = raw[:raw.rfind("```")].strip()
    parsed = json.loads(raw)
    print(f"  PASS: spoken='{parsed['spoken_response'][:80]}...'")
    print(f"         action='{parsed['action']}'")
except Exception as e:
    print(f"  FAIL: {e}")
    print(f"  Raw response: {raw if 'raw' in dir() else 'N/A'}")

print()
print("ALL TESTS COMPLETE")
