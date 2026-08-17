# 🏥 AI Voice Medical Appointment Booking Assistant

A voice-first Pipecat agent that lets patients book, reschedule, cancel, and ask about
appointments over natural speech — English, Hindi, and Kannada.

## Architecture

```
Browser (mic)                     Backend (FastAPI + Pipecat, always-on process)
─────────────                     ──────────────────────────────────────────────
React app                          WebSocket /ws
 └─ pipecat client-js  ───audio───▶  FastAPIWebsocketTransport
    (mic capture,                     │  VAD: SileroVADAnalyzer (speech start/stop)
     playback,                        ▼
     barge-in UI)                  DeepgramSTTService (streaming STT, smart_format,
                                     endpointing=300ms for turn detection)
                                       │  text
                                       ▼
                                   OpenAILLMContext + context_aggregator
                                     (conversation memory across the whole call)
                                       │
                                       ▼
                                   OpenAILLMService (gpt-4o-mini, function calling)
                                       │  when it needs real data/actions:
                                       ▼
                                   app/tools/registry.py
                                     ├─ find_doctor
                                     ├─ check_doctor_availability  ──▶ Neon Postgres
                                     ├─ book_appointment            ──▶ Neon Postgres
                                     │                                + Google Calendar (external API)
                                     ├─ cancel_appointment           ──▶ Neon Postgres + Google Calendar
                                     ├─ reschedule_appointment       ──▶ Neon Postgres + Google Calendar
                                     ├─ get_doctor_information       ──▶ Neon Postgres
                                     └─ get_clinic_information       ──▶ Neon Postgres
                                       │  tool result returned to LLM
                                       ▼
                                   ElevenLabsTTSService (streams audio back)
                                       │
                                       ▼
                                   FastAPIWebsocketTransport ───audio───▶ browser playback
```

**Why this satisfies the "no hallucinated availability" rule:** the LLM is never allowed to
state a time slot on its own — `check_doctor_availability` is the only source of truth, and the
system prompt instructs the model to call it before proposing any slot. Every write
(`book/cancel/reschedule`) goes through a dedicated tool function with its own SQL conflict
checks — the LLM cannot touch the database directly.

**Interruption / barge-in:** `PipelineParams(allow_interruptions=True)` — if VAD detects the
user speaking while the bot's TTS is still playing, Pipecat cancels the in-flight TTS/LLM turn
and immediately starts processing the new user audio.

**Turn detection:** handled by VAD start/stop-of-speech events combined with Deepgram's
`endpointing` (300ms of trailing silence closes a turn), so the bot doesn't need push-to-talk.

**Multilingual:** rather than hard-switching STT/TTS models per language, the system prompt
tells GPT-4o-mini to detect the spoken language and reply in the same one — Deepgram's `nova-2`
model and ElevenLabs' multilingual models both handle en/hi/kn natively. This also enables the
bonus mid-conversation language switching.

## Extending with a new tool (no pipeline changes needed)

1. Write an async Python function anywhere under `backend/app/tools/`.
2. Add one entry to the `TOOLS` list in `backend/app/tools/registry.py` with its name,
   description, and JSON parameter schema.
3. Done — `bot.py` loops over the registry and calls `llm.register_function()` for every
   entry automatically, and the schema is included in the LLM's tool list. You never touch
   `bot.py` again.

## Local setup

### 1. Database (Neon)
1. Create a free project at https://neon.com
2. Run `backend/app/db/schema.sql` against it (Neon SQL editor, or `psql $DATABASE_URL -f schema.sql`)
3. `cd backend && python -m app.db.seed` to insert sample doctors/clinic

### 2. Backend
```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in DATABASE_URL, DEEPGRAM_API_KEY, OPENAI_API_KEY, ELEVENLABS_API_KEY
uvicorn app.main:app --reload --port 7860
```

### 3. Frontend
```bash
cd frontend
npm install
echo "VITE_BACKEND_WS_URL=ws://localhost:7860/ws" > .env
npm run dev
```
Open the printed localhost URL, click **Start Call**, allow mic access, talk.

## Deployment

- **Backend**: needs a persistent process (WebSocket + audio streaming won't work on
  serverless functions). Use **Fly.io** or **Render** (Web Service, not serverless):
  ```bash
  cd backend
  fly launch --dockerfile Dockerfile   # or connect the repo in Render's dashboard
  fly secrets set DATABASE_URL=... DEEPGRAM_API_KEY=... OPENAI_API_KEY=... ELEVENLABS_API_KEY=...
  fly deploy
  ```
- **Frontend**: Vercel.
  ```bash
  cd frontend
  vercel --prod
  ```
  Set `VITE_BACKEND_WS_URL=wss://your-backend.fly.dev/ws` in Vercel's env vars.
  Update backend CORS `allow_origins` in `main.py` to your Vercel domain once you have it.

## Demo / Loom checklist
- [ ] Start a call, greet in English → ask for a Cardiology appointment
- [ ] Show the agent calling `check_doctor_availability` (log line) before offering a slot
- [ ] Interrupt the bot mid-sentence to show barge-in working
- [ ] Confirm and book — show the row appear in Neon + event appear in Google Calendar
- [ ] Switch to Hindi mid-call, ask to reschedule that appointment
- [ ] Ask a clinic-hours question in Kannada
- [ ] Try cancelling — show DB status flip to `cancelled`
- [ ] Walk through `registry.py` and explain adding a new tool takes one entry, no pipeline edit
- [ ] Briefly narrate the architecture diagram above

## Known gaps / TODOs before submission
- Add proper input validation + rate limiting on `/ws` (public-facing, no auth per spec).
- Add a Kannada system-prompt example utterance to reduce accidental code-switching.
- Consider Deepgram's `nova-2-general` vs a multilingual model depending on accent test results.
- Google Calendar sync is best-effort (booking still succeeds if Calendar call fails) — surface
  that failure state to hospital staff via a log/alert before production use.
