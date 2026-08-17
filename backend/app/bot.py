"""
Core Pipecat voice pipeline.
"""
import sys
from loguru import logger

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.google.llm import GoogleLLMService
from pipecat.services.elevenlabs.tts import ElevenLabsTTSService
from pipecat.transports.websocket.fastapi import (
    FastAPIWebsocketTransport,
    FastAPIWebsocketParams,
)
from pipecat.serializers.protobuf import ProtobufFrameSerializer

from app.config import settings
from app.tools.registry import TOOLS_SCHEMA, HANDLERS_BY_NAME

logger.remove()
logger.add(sys.stderr, level="DEBUG")

SYSTEM_PROMPT = """You are Riya, the AI voice receptionist for Sunrise Multispecialty Clinic.
You speak with patients over voice, so keep replies short, natural, and conversational --
like a real phone call, never like written text (no bullet points, no markdown).

You can speak English, Hindi, and Kannada. Detect the patient's language from their
speech and reply in the SAME language for the rest of the conversation, unless they switch.

Your job: help patients book, reschedule, cancel appointments, and answer questions about
doctors, specialties, and clinic timings.

STRICT RULES:
- NEVER invent or guess doctor availability. Always call check_doctor_availability first.
- Always confirm doctor, date, and time out loud with the patient BEFORE calling book_appointment.
- If you don't have information after checking your tools, say exactly: "I don't have that information."
- If no clinic data exists in a tool result, say exactly: "No clinic data configured. Please contact support."
- Ask one question at a time. Keep turns short.
- As soon as the call connects, greet the patient first, before they say anything.
"""


async def run_bot(websocket):
    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            add_wav_header=False,
            vad_analyzer=SileroVADAnalyzer(),
            vad_audio_passthrough=True,
            serializer=ProtobufFrameSerializer(),
        ),
    )

    stt = DeepgramSTTService(api_key=settings.DEEPGRAM_API_KEY)

    tts = ElevenLabsTTSService(
        api_key=settings.ELEVENLABS_API_KEY,
        voice_id=settings.ELEVENLABS_VOICE_ID,
    )

    llm = GoogleLLMService(api_key=settings.GOOGLE_API_KEY, model="gemini-flash-latest")

    for name, handler in HANDLERS_BY_NAME.items():
        async def _wrapped(params, _handler=handler):
            result = await _handler(**params.arguments)
            await params.result_callback(result)
        llm.register_function(name, _wrapped)

    context = LLMContext(
        messages=[{"role": "system", "content": SYSTEM_PROMPT}],
        tools=TOOLS_SCHEMA,
    )
    context_aggregator = LLMContextAggregatorPair(context)

    pipeline = Pipeline([
        transport.input(),
        stt,
        context_aggregator.user(),
        llm,
        tts,
        transport.output(),
        context_aggregator.assistant(),
    ])

    task = PipelineTask(
        pipeline,
        params=PipelineParams(
            allow_interruptions=True,
            enable_metrics=True,
            report_only_initial_ttfb=True,
        ),
    )


    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        await task.cancel()

    runner = PipelineRunner(handle_sigint=False)
    await runner.run(task)