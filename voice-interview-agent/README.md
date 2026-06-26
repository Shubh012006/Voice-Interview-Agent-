# Voice Interview Practice Agent

A voice-based AI mock interview agent that conducts realistic software engineering interviews, listens to your answers via microphone, asks natural follow-ups, guides you on wrong answers, and provides structured feedback — all using a **100% free** tech stack.

## Tech Stack (All Free)
| Component | Technology | Cost |
|-----------|-----------|------|
| **LLM Brain** | Google Gemini 2.0 Flash | Free tier (no credit card) |
| **Speech-to-Text** | Gemini audio understanding | Free (included with Gemini API) |
| **Text-to-Speech** | gTTS (Google Translate TTS) | Free, no API key needed |
| **Frontend UI** | Gradio | Free, open-source |

## Quick Start

### 1. Get a Free Google API Key
1. Go to [aistudio.google.com/apikey](https://aistudio.google.com/apikey)
2. Click **Create API Key** (sign in with Google — no credit card required)
3. Copy the key

### 2. Configure Environment
```bash
# Clone the repository
git clone <your-repo-url>
cd voice-interview-agent

# Create .env file with your API key
cp .env.example .env
# Open .env and paste your key:
# GOOGLE_API_KEY=your_key_here
```

### 3. Install Dependencies
Requires **Python 3.10+**
```bash
pip install -r requirements.txt
```

### 4. Run the Agent
```bash
python app.py
```
Open the URL shown in your terminal (usually `http://127.0.0.1:7860`) in your browser.

## How to Use
1. **Select your language** from the dropdown (English, Hindi, or German).
2. Click **▶ Start Interview** — the agent greets you and asks the first question (with voice).
3. Click the **Record** button on the microphone widget, speak your answer, then click **Stop**.
4. Click **📤 Submit Answer** — the agent transcribes your speech, evaluates your answer against the reference, and responds with voice. If your answer is weak, it will ask a follow-up to guide you.
5. Repeat for as many questions as you'd like.
6. Click **🏁 End & Get Feedback** to receive a structured scorecard with your strengths, areas for improvement, and an overall score.

## Updating the Q&A Dataset
The interview questions are stored in `questions.json`. To modify or add questions, simply edit this file — **no code changes are required**. Each question entry has:
```json
{
  "id": 1,
  "topic": "System Design",
  "question": "Your question here?",
  "ideal_answer": "The reference answer the LLM uses to evaluate."
}
```

## Project Structure
```
voice-interview-agent/
├── app.py              # Main application (Gradio + Gemini + gTTS)
├── questions.json      # Reference Q&A dataset (10 questions)
├── architecture_note.md # Detailed engineering decisions document
├── requirements.txt    # Python dependencies
├── .env.example        # Template for API key configuration
└── README.md           # This file
```
