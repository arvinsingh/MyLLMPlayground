#!/usr/bin/env python3
"""Script to run the LLM playground in production mode with proper logging."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from llm_playground.main import main

if __name__ == "__main__":
    config_path = Path("config.production.yaml")

    if not config_path.exists():
        print(f"Production config not found: {config_path}")
        print("Please create config.production.yaml or run with a different config.")
        sys.exit(1)

    print("Starting LLM Playground in PRODUCTION mode")
    print(f"Using config: {config_path}")
    print("Logs will be written to /var/log/llm-playground/ (or configured directory)")
    print("Console output will be minimal")
    print("")

    main(config_path)
