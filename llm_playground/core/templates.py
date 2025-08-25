"""Message template implementations for different model formats."""

from typing import List, Optional
from ..models.schemas import Message
from .interfaces import MessageTemplateInterface


class ChatMLTemplate(MessageTemplateInterface):
    """ChatML format template (used by many modern models)."""

    def format_messages(
        self,
        messages: List[Message],
        system_prompt: Optional[str] = None,
    ) -> str:
        """Format messages in ChatML format."""
        formatted_parts = []
        
        if system_prompt:
            formatted_parts.append(f"<|im_start|>system\n{system_prompt}<|im_end|>")
        
        for message in messages:
            formatted_parts.append(
                f"<|im_start|>{message.role}\n{message.content}<|im_end|>"
            )
        
        # Add assistant start token for generation
        formatted_parts.append("<|im_start|>assistant\n")
        
        return "\n".join(formatted_parts)

    def supports_system_prompt(self) -> bool:
        return True


class LlamaTemplate(MessageTemplateInterface):
    """Llama-style template with [INST] tags."""

    def format_messages(
        self,
        messages: List[Message],
        system_prompt: Optional[str] = None,
    ) -> str:
        """Format messages in Llama format."""
        formatted_parts = []
        
        # Group user/assistant pairs
        conversation_pairs = []
        current_user_msg = None
        
        for message in messages:
            if message.role == "user":
                current_user_msg = message.content
            elif message.role == "assistant" and current_user_msg:
                conversation_pairs.append((current_user_msg, message.content))
                current_user_msg = None
        
        # Handle remaining user message
        if current_user_msg:
            conversation_pairs.append((current_user_msg, None))
        
        # Format conversation
        for i, (user_msg, assistant_msg) in enumerate(conversation_pairs):
            if i == 0 and system_prompt:
                inst_content = f"{system_prompt}\n\n{user_msg}"
            else:
                inst_content = user_msg
            
            formatted_parts.append(f"[INST] {inst_content} [/INST]")
            
            if assistant_msg:
                formatted_parts.append(f" {assistant_msg}")
        
        return "".join(formatted_parts)

    def supports_system_prompt(self) -> bool:
        return True


class AlpacaTemplate(MessageTemplateInterface):
    """Alpaca instruction template."""

    def format_messages(
        self,
        messages: List[Message],
        system_prompt: Optional[str] = None,
    ) -> str:
        """Format messages in Alpaca format."""
        # Find the last user message as instruction
        instruction = ""
        for message in reversed(messages):
            if message.role == "user":
                instruction = message.content
                break
        
        if not instruction:
            instruction = "Continue the conversation."
        
        # Build context from conversation history
        context_parts = []
        if system_prompt:
            context_parts.append(system_prompt)
        
        for message in messages[:-1]:  # Exclude last user message
            if message.role == "user":
                context_parts.append(f"Human: {message.content}")
            elif message.role == "assistant":
                context_parts.append(f"Assistant: {message.content}")
        
        context = "\n".join(context_parts) if context_parts else ""
        
        if context:
            return f"### Instruction:\n{instruction}\n\n### Input:\n{context}\n\n### Response:\n"
        else:
            return f"### Instruction:\n{instruction}\n\n### Response:\n"

    def supports_system_prompt(self) -> bool:
        return True


class SimpleTemplate(MessageTemplateInterface):
    """Simple template for models without specific formatting."""

    def format_messages(
        self,
        messages: List[Message],
        system_prompt: Optional[str] = None,
    ) -> str:
        """Format messages as simple text."""
        formatted_parts = []
        
        if system_prompt:
            formatted_parts.append(system_prompt)
            formatted_parts.append("")  # Empty line
        
        for message in messages:
            if message.role == "user":
                formatted_parts.append(f"Human: {message.content}")
            elif message.role == "assistant":
                formatted_parts.append(f"Assistant: {message.content}")
            elif message.role == "system":
                formatted_parts.append(message.content)
        
        formatted_parts.append("Assistant:")
        
        return "\n".join(formatted_parts)

    def supports_system_prompt(self) -> bool:
        return True


# Template registry for easy access
TEMPLATE_REGISTRY = {
    "chatml": ChatMLTemplate,
    "llama": LlamaTemplate,
    "alpaca": AlpacaTemplate,
    "simple": SimpleTemplate,
}


def get_template(template_name: str) -> MessageTemplateInterface:
    """Get a template instance by name."""
    if template_name not in TEMPLATE_REGISTRY:
        raise ValueError(f"Unknown template: {template_name}. Available: {list(TEMPLATE_REGISTRY.keys())}")
    
    return TEMPLATE_REGISTRY[template_name]()
