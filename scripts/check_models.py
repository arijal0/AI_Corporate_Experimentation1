"""Send one tiny test request to each configured model using the experiment settings.

Usage:
    python scripts/check_models.py
    python scripts/check_models.py --only anthropic_model

Confirms the key, model ID, and generation parameters are accepted. Uses a neutral test
prompt (not experiment data) and writes nothing to outputs/.
"""

import argparse

from common import load_experiment_config, load_models_config
from generate_outputs import call_model

TEST_PROMPT = "Reply with exactly one word: ready"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", help="model_id to check")
    args = parser.parse_args()

    config = load_experiment_config()
    for model in load_models_config():
        if args.only and model["model_id"] != args.only:
            continue
        label = f"{model['model_id']} ({model.get('model_name')})"
        if not model.get("model_name"):
            print(f"SKIP  {label}: model_name not set")
            continue
        try:
            result = call_model(model, TEST_PROMPT, config)
            print(f"OK    {label}: text={result['text']!r} version={result['model_version']} "
                  f"finish={result['finish_reason']}")
        except Exception as exc:
            print(f"FAIL  {label}: {type(exc).__name__}: {str(exc)[:400]}")


if __name__ == "__main__":
    main()
