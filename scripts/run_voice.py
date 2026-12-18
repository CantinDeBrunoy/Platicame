"""Lance le serveur vocal seul, avec la page de test : http://127.0.0.1:7860/voice/test

Usage : python scripts/run_voice.py [--host 127.0.0.1] [--port 7860] [--preload]

`--preload` charge Whisper et la synthèse vocale au démarrage et réveille le modèle du
tuteur dans Ollama, pour que le premier appel décroche sans attendre.
Réglages : variables PLATICAME_VOICE_* (voir app/voice/config.py) et PLATICAME_MODEL_TUTOR.
"""

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def preload() -> None:
    """Charge les modèles locaux et réveille le LLM du tuteur."""
    from app.config import get_settings
    from app.llm.ollama import OllamaClient
    from app.voice.config import get_voice_settings
    from app.voice.services import create_tts, load_whisper

    voice, settings = get_voice_settings(), get_settings()
    load_whisper(voice)
    create_tts(voice, 1.0)
    model = voice.tutor_model or settings.model_tutor

    async def wake() -> None:
        async with OllamaClient(
            settings.ollama_url, model, keep_alive=voice.ollama_keep_alive
        ) as client:
            await client.chat([{"role": "user", "content": "Hola"}], options={"num_predict": 1})

    asyncio.run(wake())
    print(f"Modèles chargés (Whisper, synthèse vocale, {model}).")


def main() -> None:
    from app.voice.config import get_voice_settings

    voice = get_voice_settings()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default=voice.host)
    parser.add_argument("--port", type=int, default=voice.port)
    parser.add_argument("--preload", action="store_true")
    args = parser.parse_args()

    if args.preload:
        preload()

    import uvicorn

    from app.voice.server import create_voice_app

    print(f"Page de test : http://{args.host}:{args.port}/voice/test")
    uvicorn.run(create_voice_app(), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
