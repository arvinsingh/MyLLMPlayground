#!/usr/bin/env python3
"""Script to download models for different backends."""

import argparse
import logging
import sys
from pathlib import Path
from typing import Optional

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def download_transformers_model(model_name: str, output_dir: Optional[Path] = None) -> None:
    """Download a Transformers model from Hugging Face.
    
    Args:
        model_name: Name of the model on Hugging Face
        output_dir: Optional output directory
    """
    try:
        from transformers import AutoTokenizer, AutoModelForCausalLM
        import torch
    except ImportError:
        logger.error("transformers not installed. Install with: pip install transformers torch")
        sys.exit(1)
    
    logger.info(f"Downloading Transformers model: {model_name}")
    
    try:
        logger.info("Downloading tokenizer...")
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        
        logger.info("Downloading model...")
        model = AutoModelForCausalLM.from_pretrained(
            model_name,
            torch_dtype=torch.float16,
        )
        
        if output_dir:
            logger.info(f"Saving to {output_dir}")
            output_dir.mkdir(parents=True, exist_ok=True)
            tokenizer.save_pretrained(output_dir)
            model.save_pretrained(output_dir)
        
        logger.info("Download completed successfully")
        
    except Exception as e:
        logger.error(f"Failed to download model: {e}")
        sys.exit(1)


def download_llama_cpp_model(model_url: str, output_path: Path) -> None:
    """Download a GGUF model for llama.cpp.
    
    Args:
        model_url: URL to the GGUF model file
        output_path: Output path for the model file
    """
    try:
        import requests
        from tqdm import tqdm
    except ImportError:
        logger.error("requests and tqdm required. Install with: pip install requests tqdm")
        sys.exit(1)
    
    logger.info(f"Downloading GGUF model from: {model_url}")
    
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        response = requests.get(model_url, stream=True)
        response.raise_for_status()
        
        total_size = int(response.headers.get('content-length', 0))
        
        with open(output_path, 'wb') as f, tqdm(
            desc=output_path.name,
            total=total_size,
            unit='B',
            unit_scale=True,
            unit_divisor=1024,
        ) as pbar:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
                    pbar.update(len(chunk))
        
        logger.info(f"Download completed: {output_path}")
        
    except Exception as e:
        logger.error(f"Failed to download model: {e}")
        sys.exit(1)


def pull_ollama_model(model_name: str) -> None:
    """Pull a model using Ollama.
    
    Args:
        model_name: Name of the Ollama model
    """
    try:
        import ollama
    except ImportError:
        logger.error("ollama not installed. Install with: pip install ollama")
        sys.exit(1)
    
    logger.info(f"Pulling Ollama model: {model_name}")
    
    try:
        client = ollama.Client()
        client.pull(model_name)
        logger.info("Pull completed successfully")
        
    except Exception as e:
        logger.error(f"Failed to pull model: {e}")
        sys.exit(1)


def main():
    """Main entry point for the download script."""
    parser = argparse.ArgumentParser(description="Download models for LLM backends")
    
    subparsers = parser.add_subparsers(dest="backend", help="Backend type")
    
    transformers_parser = subparsers.add_parser("transformers", help="Download Transformers model")
    transformers_parser.add_argument("model_name", help="Model name on Hugging Face")
    transformers_parser.add_argument("--output-dir", type=Path, help="Output directory")
    
    llama_cpp_parser = subparsers.add_parser("llama-cpp", help="Download GGUF model")
    llama_cpp_parser.add_argument("model_url", help="URL to GGUF model file")
    llama_cpp_parser.add_argument("output_path", type=Path, help="Output path for model file")
    
    ollama_parser = subparsers.add_parser("ollama", help="Pull Ollama model")
    ollama_parser.add_argument("model_name", help="Ollama model name")
    
    vllm_parser = subparsers.add_parser("vllm", help="Download model for vLLM (same as Transformers)")
    vllm_parser.add_argument("model_name", help="Model name on Hugging Face")
    vllm_parser.add_argument("--output-dir", type=Path, help="Output directory")
    
    args = parser.parse_args()
    
    if args.backend is None:
        parser.print_help()
        sys.exit(1)
    
    if args.backend == "transformers":
        download_transformers_model(args.model_name, args.output_dir)
    elif args.backend == "llama-cpp":
        download_llama_cpp_model(args.model_url, args.output_path)
    elif args.backend == "ollama":
        pull_ollama_model(args.model_name)
    elif args.backend == "vllm":
        download_transformers_model(args.model_name, args.output_dir)


if __name__ == "__main__":
    main()
