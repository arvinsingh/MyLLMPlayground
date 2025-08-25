#!/usr/bin/env python3
"""Script to verify model loading and inference pipelines."""

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from llm_playground.config.settings import load_config_from_file
from llm_playground.utils.verification import run_verification_tests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def main():
    """Main entry point for the verification script."""
    parser = argparse.ArgumentParser(description="Verify LLM pipeline functionality")
    parser.add_argument(
        "--config",
        type=Path,
        default="config.yaml",
        help="Path to configuration file"
    )
    parser.add_argument(
        "--model",
        type=str,
        help="Specific model to test (default: test all models)"
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Output file for results (JSON format)"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    if not args.config.exists():
        logger.error(f"Configuration file not found: {args.config}")
        sys.exit(1)
    
    try:
        settings = load_config_from_file(args.config)
        logger.info(f"Loaded configuration from {args.config}")
    except Exception as e:
        logger.error(f"Failed to load configuration: {e}")
        sys.exit(1)
    
    models_to_test = []
    if args.model:
        if args.model not in settings.models:
            logger.error(f"Model '{args.model}' not found in configuration")
            sys.exit(1)
        models_to_test.append(settings.models[args.model])
        logger.info(f"Testing specific model: {args.model}")
    else:
        models_to_test = list(settings.models.values())
        logger.info(f"Testing all {len(models_to_test)} models")
    
    backend_configs = {
        backend_type: backend_config.model_dump()
        for backend_type, backend_config in [
            ("transformers", settings.transformers),
            ("llama_cpp", settings.llama_cpp),
            ("vllm", settings.vllm),
            ("ollama", settings.ollama),
        ]
    }
    
    logger.info("Starting pipeline verification...")
    
    try:
        results = await run_verification_tests(models_to_test, backend_configs)
        
        print("\n" + "="*60)
        print("PIPELINE VERIFICATION RESULTS")
        print("="*60)
        print(f"Total models tested: {results['total_models']}")
        print(f"Successful: {results['successful_models']}")
        print(f"Failed: {results['failed_models']}")
        print()
        
        for result in results["results"]:
            status = "✅ PASS" if result["overall_success"] else "❌ FAIL"
            print(f"{status} {result['model_name']} ({result['backend']})")
            
            if not result["overall_success"]:
                for test_type in ["loading", "generation", "assistant"]:
                    test_result = result.get(test_type)
                    if test_result and not test_result.get("success", True):
                        print(f"  └─ {test_type}: {test_result.get('error', 'Unknown error')}")
            print()
        
        if args.output:
            with open(args.output, 'w') as f:
                json.dump(results, f, indent=2, default=str)
            logger.info(f"Results saved to {args.output}")
        
        if results["failed_models"] > 0:
            logger.warning("Some models failed verification")
            sys.exit(1)
        else:
            logger.info("All models passed verification")
            sys.exit(0)
        
    except Exception as e:
        logger.error(f"Verification failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
