"""List the model IDs each API key can access (read-only; also confirms the keys work).

Usage:
    python scripts/list_models.py
    python scripts/list_models.py --filter haiku
"""

import argparse
import os

from dotenv import load_dotenv

from common import ROOT


def list_openai():
    from openai import OpenAI

    return sorted(m.id for m in OpenAI().models.list())


def list_anthropic():
    import anthropic

    return sorted(m.id for m in anthropic.Anthropic().models.list(limit=1000))


def list_google():
    from google import genai

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return sorted(m.name.removeprefix("models/") for m in client.models.list())


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--filter", default="", help="case-insensitive substring")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")

    for name, fn in (("openai", list_openai), ("anthropic", list_anthropic), ("google", list_google)):
        print(f"== {name} ==")
        try:
            ids = [m for m in fn() if args.filter.lower() in m.lower()]
            print("\n".join(f"  {m}" for m in ids) or "  (no matches)")
        except Exception as exc:
            print(f"  ERROR {type(exc).__name__}: {str(exc)[:300]}")


if __name__ == "__main__":
    main()
