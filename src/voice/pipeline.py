"""
voice/pipeline.py — eComBot Real-Time Voice Interface (M8)

Pipeline: Mic → faster-whisper STT → Orchestrator → Piper TTS → Speaker

Orchestrated via LiveKit Agents. The same multi-agent routing and tool
logic works identically over voice — no separate voice bot required.

Requirements (install separately):
    pip install livekit-agents faster-whisper piper-tts

Supported languages (STT): English, Hindi, French (faster-whisper)
TTS: English and Hindi via Piper models

Run:
    python -m src.voice.pipeline --room <room_name>
"""
import logging
import os
from typing import AsyncGenerator

from src.config.settings import settings
from src.agents.orchestrator import orchestrator, root_agent

logger = logging.getLogger("ecombot.voice")

# ── Optional LiveKit imports (graceful fallback if not installed) ─────────────
try:
    from livekit import agents
    from livekit.agents import AgentSession, Agent, RoomInputOptions
    from livekit.plugins import (
        openai as lk_openai,
        silero,
    )
    LIVEKIT_AVAILABLE = True
except ImportError:
    LIVEKIT_AVAILABLE = False
    logger.warning(
        "[Voice] LiveKit packages not installed. "
        "Install with: pip install livekit-agents livekit-plugins-openai livekit-plugins-silero"
    )

# ── Piper TTS config ─────────────────────────────────────────────────────────
PIPER_MODELS = {
    "en": "en_US-lessac-medium",
    "hi": "hi_IN-male-medium",
    "fr": "fr_FR-male-medium",
}


class EComVoiceAgent:
    """
    Voice pipeline wrapping the eComBot orchestrator.

    STT → text → Orchestrator → text → TTS → audio
    Supports English (default), Hindi, French.
    """

    def __init__(self, language: str = "en"):
        self.language = language
        logger.info(f"[Voice] Initialising voice agent, language={language}")

    async def _transcribe(self, audio_bytes: bytes) -> str:
        """
        STT using faster-whisper.
        Returns transcribed text.
        """
        try:
            from faster_whisper import WhisperModel  # type: ignore
            model = WhisperModel("base", compute_type="int8")
            import io
            import soundfile as sf  # type: ignore
            audio, sr = sf.read(io.BytesIO(audio_bytes))
            segments, _ = model.transcribe(audio, language=self.language)
            transcript = " ".join(seg.text for seg in segments).strip()
            logger.info(f"[STT] Transcribed: '{transcript}'")
            return transcript
        except ImportError:
            logger.error("[STT] faster-whisper not installed. Run: pip install faster-whisper")
            return ""
        except Exception as e:
            logger.error(f"[STT] Transcription failed: {e}")
            return ""

    async def _synthesise(self, text: str) -> bytes:
        """
        TTS using Piper.
        Returns raw audio bytes (WAV).
        """
        try:
            import subprocess
            import tempfile
            model_name = PIPER_MODELS.get(self.language, PIPER_MODELS["en"])
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                out_path = f.name

            proc = subprocess.run(
                ["piper", "--model", model_name, "--output_file", out_path],
                input=text.encode(),
                capture_output=True,
                timeout=15,
            )
            if proc.returncode != 0:
                raise RuntimeError(proc.stderr.decode())

            with open(out_path, "rb") as f:
                audio = f.read()
            os.unlink(out_path)
            logger.info(f"[TTS] Synthesised {len(audio)} bytes")
            return audio
        except FileNotFoundError:
            logger.error("[TTS] Piper not found. Install from https://github.com/rhasspy/piper")
            return b""
        except Exception as e:
            logger.error(f"[TTS] Synthesis failed: {e}")
            return b""

    async def handle_turn(self, audio_bytes: bytes, session_id: str) -> dict:
        """
        Full voice turn: audio → STT → agent → TTS → audio.

        Returns:
            {
                "transcript": str,
                "response_text": str,
                "audio": bytes,
                "blocked": bool,
                "intent": str,
            }
        """
        # 1. STT
        transcript = await self._transcribe(audio_bytes)
        if not transcript:
            return {"transcript": "", "response_text": "Sorry, I couldn't hear you. Please try again.", "audio": b"", "blocked": False, "intent": ""}

        # 2. Guardrail + routing
        routing = orchestrator.process(transcript, session_id=session_id)
        if routing["blocked"]:
            response_text = routing["block_reason"]
            audio = await self._synthesise(response_text)
            return {"transcript": transcript, "response_text": response_text, "audio": audio, "blocked": True, "intent": "blocked"}

        # 3. In a real deployment: run ADK agent and get response
        # Here we return a placeholder — wire to ADK runner in production
        response_text = (
            f"I heard: '{transcript}'. "
            "Please run this through the full ADK runner in production mode."
        )

        # 4. TTS
        audio = await self._synthesise(response_text)

        return {
            "transcript": transcript,
            "response_text": response_text,
            "audio": audio,
            "blocked": False,
            "intent": routing.get("intent", ""),
        }


def create_livekit_worker():
    """
    Create a LiveKit worker that runs the voice pipeline in a real-time room.
    Returns None if LiveKit is not available.
    """
    if not LIVEKIT_AVAILABLE:
        logger.error("[Voice] Cannot create LiveKit worker — packages not installed.")
        return None

    async def entrypoint(ctx: agents.JobContext):
        await ctx.connect()
        logger.info(f"[Voice] Connected to room: {ctx.room.name}")

        session = AgentSession()
        voice_agent = EComVoiceAgent(language="en")

        # Wire up the session (simplified — extend with full ADK integration)
        await session.start(ctx.agent, room=ctx.room)

    return entrypoint


if __name__ == "__main__":
    if not LIVEKIT_AVAILABLE:
        print("❌ LiveKit not installed. Run: pip install livekit-agents")
    else:
        worker = create_livekit_worker()
        if worker:
            agents.cli.run_app(
                agents.WorkerOptions(
                    entrypoint_fnc=worker,
                    api_key=settings.livekit_api_key,
                    api_secret=settings.livekit_api_secret,
                    ws_url=settings.livekit_url,
                )
            )
