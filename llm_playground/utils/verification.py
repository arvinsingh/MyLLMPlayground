"""Pipeline verification utilities."""

import asyncio
import logging
from typing import Dict, List, Optional

from ..models.schemas import (
    GenerationParameters,
    GenerationRequest,
    AssistantRequest,
    Message,
    InferenceBackend,
)
from ..backends.factory import BackendManager
from ..config.settings import ModelConfig

logger = logging.getLogger(__name__)


class PipelineVerifier:
    """Verifies that model loading and inference pipelines work correctly."""

    def __init__(self, backend_manager: BackendManager):
        self.backend_manager = backend_manager

    async def verify_model_loading(
        self,
        model_config: ModelConfig,
        backend_config: Dict,
    ) -> Dict[str, any]:
        """Verify that a model can be loaded successfully.
        
        Args:
            model_config: Model configuration
            backend_config: Backend configuration
            
        Returns:
            Verification results
        """
        logger.info(f"Verifying model loading for: {model_config.name}")
        
        result = {
            "model_name": model_config.name,
            "backend": model_config.backend,
            "success": False,
            "error": None,
            "model_info": None,
        }
        
        try:
            await self.backend_manager.load_model(model_config, backend_config)
            
            is_loaded = await self.backend_manager.is_model_loaded()
            if not is_loaded:
                result["error"] = "Model reported as not loaded after loading"
                return result
            
            model_info = await self.backend_manager.get_model_info()
            result["model_info"] = model_info
            
            result["success"] = True
            logger.info(f"Model loading verification passed: {model_config.name}")
            
        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Model loading verification failed: {model_config.name} - {e}")
        
        return result

    async def verify_generation(
        self,
        test_prompt: str = "Hello, how are you?",
        parameters: Optional[GenerationParameters] = None,
    ) -> Dict[str, any]:
        """Verify that text generation works.
        
        Args:
            test_prompt: Test prompt for generation
            parameters: Generation parameters
            
        Returns:
            Verification results
        """
        logger.info("Verifying text generation")
        
        result = {
            "test_type": "generation",
            "success": False,
            "error": None,
            "response": None,
            "prompt": test_prompt,
        }
        
        try:
            backend = self.backend_manager.current_backend
            if backend is None:
                result["error"] = "No model loaded"
                return result
            
            if parameters is None:
                parameters = GenerationParameters(
                    temperature=0.7,
                    max_tokens=50,
                    top_p=0.9,
                )
            
            response = await backend.generate(test_prompt, parameters)
            
            if not response.generated_text:
                result["error"] = "Empty generated text"
                return result
            
            result["response"] = {
                "generated_text": response.generated_text,
                "backend": response.backend,
                "model_name": response.model_name,
                "metadata": response.metadata,
            }
            result["success"] = True
            logger.info("Text generation verification passed")
            
        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Text generation verification failed: {e}")
        
        return result

    async def verify_assistant(
        self,
        test_messages: Optional[List[Message]] = None,
        system_prompt: Optional[str] = None,
        parameters: Optional[GenerationParameters] = None,
    ) -> Dict[str, any]:
        """Verify that assistant mode works.
        
        Args:
            test_messages: Test conversation messages
            system_prompt: System prompt
            parameters: Generation parameters
            
        Returns:
            Verification results
        """
        logger.info("Verifying assistant mode")
        
        result = {
            "test_type": "assistant",
            "success": False,
            "error": None,
            "response": None,
            "messages": test_messages,
        }
        
        try:
            backend = self.backend_manager.current_backend
            if backend is None:
                result["error"] = "No model loaded"
                return result
            
            if test_messages is None:
                test_messages = [
                    Message(role="user", content="Hello! Can you help me?")
                ]
            
            if parameters is None:
                parameters = GenerationParameters(
                    temperature=0.7,
                    max_tokens=100,
                    top_p=0.9,
                )
            
            response = await backend.chat(test_messages, system_prompt, parameters)
            
            if not response.message.content:
                result["error"] = "Empty assistant response"
                return result
            
            result["response"] = {
                "message": {
                    "role": response.message.role,
                    "content": response.message.content,
                },
                "conversation_length": len(response.conversation),
                "backend": response.backend,
                "model_name": response.model_name,
                "metadata": response.metadata,
            }
            result["success"] = True
            logger.info("Assistant mode verification passed")
            
        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Assistant mode verification failed: {e}")
        
        return result

    async def verify_full_pipeline(
        self,
        model_config: ModelConfig,
        backend_config: Dict,
    ) -> Dict[str, any]:
        """Run complete pipeline verification.
        
        Args:
            model_config: Model configuration
            backend_config: Backend configuration
            
        Returns:
            Complete verification results
        """
        logger.info(f"Running full pipeline verification for: {model_config.name}")
        
        results = {
            "model_name": model_config.name,
            "backend": model_config.backend,
            "template": model_config.template,
            "overall_success": False,
            "loading": None,
            "generation": None,
            "assistant": None,
        }
        
        try:
            loading_result = await self.verify_model_loading(model_config, backend_config)
            results["loading"] = loading_result
            
            if not loading_result["success"]:
                logger.error("Model loading failed, skipping other tests")
                return results
            
            generation_result = await self.verify_generation()
            results["generation"] = generation_result
            
            assistant_result = await self.verify_assistant()
            results["assistant"] = assistant_result
            
            results["overall_success"] = all([
                loading_result["success"],
                generation_result["success"],
                assistant_result["success"],
            ])
            
            if results["overall_success"]:
                logger.info(f"Full pipeline verification passed: {model_config.name}")
            else:
                logger.warning(f"Some pipeline tests failed: {model_config.name}")
            
        except Exception as e:
            logger.error(f"Pipeline verification error: {e}")
            results["error"] = str(e)
        
        finally:
            try:
                await self.backend_manager.unload_model()
            except Exception as e:
                logger.warning(f"Error during cleanup: {e}")
        
        return results


async def run_verification_tests(
    model_configs: List[ModelConfig],
    backend_configs: Dict[InferenceBackend, Dict],
) -> Dict[str, any]:
    """Run verification tests for multiple models.
    
    Args:
        model_configs: List of model configurations to test
        backend_configs: Backend configurations
        
    Returns:
        Verification results for all models
    """
    logger.info(f"Running verification tests for {len(model_configs)} models")
    
    backend_manager = BackendManager()
    verifier = PipelineVerifier(backend_manager)
    
    results = {
        "total_models": len(model_configs),
        "successful_models": 0,
        "failed_models": 0,
        "results": [],
    }
    
    for model_config in model_configs:
        logger.info(f"Testing model: {model_config.name}")
        
        backend_config = backend_configs.get(model_config.backend, {})
        
        model_result = await verifier.verify_full_pipeline(model_config, backend_config)
        results["results"].append(model_result)
        
        if model_result["overall_success"]:
            results["successful_models"] += 1
        else:
            results["failed_models"] += 1
    
    logger.info(f"Verification completed: {results['successful_models']}/{results['total_models']} models passed")
    
    return results
