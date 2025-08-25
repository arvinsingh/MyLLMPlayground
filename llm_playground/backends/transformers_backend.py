"""Transformers/HuggingFace backend implementation."""

import asyncio
import logging
from typing import Any, Dict, List, Optional
import torch
from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    BitsAndBytesConfig,
    pipeline,
)

from ..core.interfaces import LLMBackend, MessageTemplateInterface
from ..models.schemas import (
    GenerationParameters,
    GenerationResponse,
    AssistantResponse,
    Message,
    InferenceBackend,
)

logger = logging.getLogger(__name__)


class TransformersBackend(LLMBackend):
    """Transformers/HuggingFace backend implementation."""

    def __init__(self, template: Optional[MessageTemplateInterface] = None):
        super().__init__(template)
        self.model = None
        self.tokenizer = None
        self.pipeline = None
        self.device = None

    def get_backend_type(self) -> InferenceBackend:
        """Get the backend type."""
        return InferenceBackend.TRANSFORMERS

    async def load_model(self, model_path: str, **kwargs) -> None:
        """Load a model using Transformers."""
        logger.info(f"Loading model from {model_path} using Transformers backend")
        
        try:
            device = kwargs.get("device", "auto")
            torch_dtype = kwargs.get("torch_dtype", "auto")
            load_in_8bit = kwargs.get("load_in_8bit", False)
            load_in_4bit = kwargs.get("load_in_4bit", False)
            trust_remote_code = kwargs.get("trust_remote_code", False)
            use_fast_tokenizer = kwargs.get("use_fast_tokenizer", True)
            
            if device == "auto":
                if torch.cuda.is_available():
                    self.device = "cuda"
                elif torch.backends.mps.is_available():
                    self.device = "mps"
                else:
                    self.device = "cpu"
            else:
                self.device = device
            
            if torch_dtype == "auto":
                if self.device == "cuda":
                    torch_dtype = torch.float16
                else:
                    torch_dtype = torch.float32
            elif torch_dtype == "float16":
                torch_dtype = torch.float16
            elif torch_dtype == "bfloat16":
                torch_dtype = torch.bfloat16
            else:
                torch_dtype = torch.float32
            
            quantization_config = None
            if load_in_4bit:
                quantization_config = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_compute_dtype=torch_dtype,
                    bnb_4bit_use_double_quant=True,
                    bnb_4bit_quant_type="nf4"
                )
            elif load_in_8bit:
                quantization_config = BitsAndBytesConfig(load_in_8bit=True)
            
            logger.info("Loading tokenizer...")
            self.tokenizer = AutoTokenizer.from_pretrained(
                model_path,
                trust_remote_code=trust_remote_code,
                use_fast=use_fast_tokenizer,
            )
            
            if self.tokenizer.pad_token is None:
                self.tokenizer.pad_token = self.tokenizer.eos_token
            
            logger.info("Loading model...")
            model_kwargs = {
                "pretrained_model_name_or_path": model_path,
                "torch_dtype": torch_dtype,
                "trust_remote_code": trust_remote_code,
                "device_map": "auto" if self.device != "cpu" else None,
            }
            
            if quantization_config:
                model_kwargs["quantization_config"] = quantization_config
            
            self.model = AutoModelForCausalLM.from_pretrained(**model_kwargs)
            
            if self.device == "cpu" or not hasattr(self.model, "hf_device_map"):
                self.model = self.model.to(self.device)
            
            # Create pipeline for easier generation
            # Don't pass device if model was loaded with device_map (accelerate)
            pipeline_kwargs = {
                "task": "text-generation",
                "model": self.model,
                "tokenizer": self.tokenizer,
            }
            
            # Only add device if model doesn't have device_map (not using accelerate)
            if not hasattr(self.model, "hf_device_map") and self.device != "auto":
                pipeline_kwargs["device"] = self.device
            
            self.pipeline = pipeline(**pipeline_kwargs)
            
            self._model_loaded = True
            self._model_info = {
                "model_path": model_path,
                "device": self.device,
                "torch_dtype": str(torch_dtype),
                "quantization": "4bit" if load_in_4bit else "8bit" if load_in_8bit else "none",
                "vocab_size": self.tokenizer.vocab_size,
                "model_max_length": getattr(self.tokenizer, "model_max_length", "unknown"),
            }
            
            logger.info(f"Model loaded successfully on {self.device}")
            
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            await self.unload_model()
            raise

    async def unload_model(self) -> None:
        """Unload the currently loaded model."""
        logger.info("Unloading Transformers model")
        
        if self.model is not None:
            del self.model
            self.model = None
        
        if self.tokenizer is not None:
            del self.tokenizer
            self.tokenizer = None
        
        if self.pipeline is not None:
            del self.pipeline
            self.pipeline = None
        
        self.device = None
        self._model_loaded = False
        self._model_info = {}
        
        # Clear GPU cache if using CUDA
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    async def generate(
        self,
        prompt: str,
        parameters: GenerationParameters,
    ) -> GenerationResponse:
        """Generate text using the loaded model."""
        if not self._model_loaded or self.pipeline is None:
            raise RuntimeError("Model not loaded")
        
        logger.debug(f"Generating text for prompt: {prompt[:100]}...")
        
        try:
            generation_kwargs = {
                "max_new_tokens": parameters.max_tokens,
                "temperature": parameters.temperature,
                "top_p": parameters.top_p,
                "top_k": parameters.top_k,
                "repetition_penalty": parameters.repetition_penalty,
                "do_sample": parameters.temperature > 0,
                "pad_token_id": self.tokenizer.eos_token_id,
                "eos_token_id": self.tokenizer.eos_token_id,
            }

            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                lambda: self.pipeline(
                    prompt,
                    return_full_text=False,
                    **generation_kwargs
                )
            )
            
            generated_text = result[0]["generated_text"]
            
            if parameters.stop_sequences:
                for stop_seq in parameters.stop_sequences:
                    if stop_seq in generated_text:
                        generated_text = generated_text.split(stop_seq)[0]
            
            # Additional cleanup to prevent continuing conversation
            # Remove any text that starts a new message from anyone
            cleanup_patterns = [
                "\nHuman:", "\nUser:", "\nQ:", "\nA:",
                "\n\nHuman:", "\n\nUser:", "\n\nQ:", "\n\nA:",
                "\nAssistant:", "\nChat Assistant:", "\nAI:",
                "\n\nAssistant:", "\n\nChat Assistant:", "\n\nAI:",
                # Names and generic patterns
                "\nJohn:", "\nAlice:", "\nBob:", "\nUser1:", "\nUser2:",
                "\nMe:", "\nYou:", "\nThem:", "\nPerson:",
            ]
            
            for stop_pattern in cleanup_patterns:
                if stop_pattern in generated_text:
                    generated_text = generated_text.split(stop_pattern)[0]
                    break  # Stop after first match to avoid over-trimming
            
            return GenerationResponse(
                generated_text=generated_text,
                prompt=prompt,
                parameters_used=parameters,
                backend=self.get_backend_type(),
                model_name=self._model_info.get("model_path", "unknown"),
                metadata={
                    "device": self.device,
                    "torch_dtype": self._model_info.get("torch_dtype", "unknown"),
                }
            )
            
        except Exception as e:
            logger.error(f"Generation failed: {e}")
            raise

    async def chat(
        self,
        messages: List[Message],
        system_prompt: Optional[str],
        parameters: GenerationParameters,
    ) -> AssistantResponse:
        """Generate a response in assistant mode."""
        if not self.template:
            raise RuntimeError("Message template not configured")
        
        formatted_prompt = self.template.format_messages(messages, system_prompt)
        
        chat_parameters = parameters.model_copy()
        if not chat_parameters.stop_sequences:
            chat_parameters.stop_sequences = []
        
        additional_stops = [
            "\nHuman:", "\nUser:", "\nQ:", "\nA:",
            "\n\nHuman:", "\n\nUser:", "\n\nQ:", "\n\nA:",
            "\nAssistant:", "\nChat Assistant:", "\nAI:",
            "\n\nAssistant:", "\n\nChat Assistant:", "\n\nAI:",
            # Names and generic patterns
            "\nJohn:", "\nAlice:", "\nBob:", "\nUser1:", "\nUser2:",
            "\nMe:", "\nYou:", "\nThem:", "\nPerson:",
        ]
        for stop in additional_stops:
            if stop not in chat_parameters.stop_sequences:
                chat_parameters.stop_sequences.append(stop)
        
        generation_response = await self.generate(formatted_prompt, chat_parameters)
        
        assistant_message = Message(
            role="assistant",
            content=generation_response.generated_text.strip()
        )
        
        conversation = messages.copy()
        conversation.append(assistant_message)
        
        return AssistantResponse(
            message=assistant_message,
            conversation=conversation,
            parameters_used=parameters,
            backend=self.get_backend_type(),
            model_name=self._model_info.get("model_path", "unknown"),
            metadata=generation_response.metadata
        )
