#!/usr/bin/env python3
"""Script to run the LLM playground in development mode with verbose logging."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from llm_playground.main import main

if __name__ == "__main__":
    config_path = Path("config.development.yaml")
    
    if not config_path.exists():
        print(f"Development config not found: {config_path}")
        print("Please create config.development.yaml or run with a different config.")
        sys.exit(1)
    
    print("Starting LLM Playground in DEVELOPMENT mode")
    print(f"Using config: {config_path}")
    print("Verbose logging enabled")
    print("Auto-reload enabled")
    print("Console output enabled")
    print("")
    
    main(config_path)
