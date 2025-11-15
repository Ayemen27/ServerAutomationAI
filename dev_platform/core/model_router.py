"""
LiteLLM Model Router
Unified interface for multiple free AI models with failover
"""

import time
import logging
from typing import Optional, Dict, Any, List
from litellm import completion, acompletion
from litellm.exceptions import RateLimitError, APIError, Timeout

from .secrets_manager import get_secrets_manager
from .cache_manager import get_cache_manager


logger = logging.getLogger(__name__)


class ModelRouter:
    """
    Intelligent model router with failover support
    
    Features:
    - Multiple free models (Groq, Gemini, Mistral, HuggingFace)
    - Automatic failover on errors
    - Rate limit handling
    - Usage tracking
    - Response caching
    """
    
    def __init__(self):
        self.secrets = get_secrets_manager()
        self.cache = get_cache_manager()
        
        # Model priorities (fastest first)
        self.model_priority = [
            {
                "provider": "groq",
                "model": "llama-3.3-70b-versatile",
                "max_tokens": 8000,
                "speed": "fastest"
            },
            {
                "provider": "gemini",
                "model": "gemini-1.5-flash",
                "max_tokens": 8000,
                "speed": "very_fast"
            },
            {
                "provider": "mistral",
                "model": "mistral-large-latest",
                "max_tokens": 8000,
                "speed": "fast"
            }
        ]
        
        # Check which models are available
        self.available_models = self._check_available_models()
        
        if not self.available_models:
            logger.warning("No AI models configured! Please add API keys to .env file")
    
    def _check_available_models(self) -> List[Dict]:
        """Check which models have valid API keys"""
        keys_status = self.secrets.validate_model_keys()
        available = []
        
        for model_config in self.model_priority:
            provider = model_config["provider"]
            if keys_status.get(provider):
                available.append(model_config)
        
        logger.info(f"Available models: {[m['provider'] for m in available]}")
        return available
    
    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        use_cache: bool = True,
        retry_count: int = 3
    ) -> Dict[str, Any]:
        """
        Send chat completion request with automatic failover
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Randomness (0.0 - 2.0)
            max_tokens: Max response tokens
            use_cache: Use cached responses if available
            retry_count: Number of retries per model
        
        Returns:
            Dict with 'content', 'model', 'tokens_used', 'time_taken'
        """
        if not self.available_models:
            return {
                "content": "Error: No AI models configured. Please add API keys to .env file",
                "model": "none",
                "tokens_used": 0,
                "time_taken": 0,
                "error": "no_models_configured"
            }
        
        # Check cache if enabled
        if use_cache:
            cache_key = self._generate_cache_key(messages, temperature)
            cached = self.cache.cache_get(cache_key)
            if cached:
                logger.info(f"Cache hit for request")
                return cached
        
        # Try each model in priority order
        last_error = None
        for model_config in self.available_models:
            for attempt in range(retry_count):
                try:
                    result = self._call_model(
                        model_config,
                        messages,
                        temperature,
                        max_tokens or model_config["max_tokens"]
                    )
                    
                    # Cache successful response
                    if use_cache and result.get("content"):
                        cache_key = self._generate_cache_key(messages, temperature)
                        self.cache.cache_set(cache_key, result, expire=3600)  # 1 hour
                    
                    return result
                
                except RateLimitError as e:
                    logger.warning(f"{model_config['provider']} rate limit hit, trying next model...")
                    last_error = f"Rate limit: {str(e)}"
                    break  # Skip to next model
                
                except (APIError, Timeout) as e:
                    logger.warning(f"{model_config['provider']} error (attempt {attempt+1}/{retry_count}): {e}")
                    last_error = str(e)
                    if attempt < retry_count - 1:
                        time.sleep(2 ** attempt)  # Exponential backoff
                    continue
                
                except Exception as e:
                    logger.error(f"{model_config['provider']} unexpected error: {e}")
                    last_error = str(e)
                    break
        
        # All models failed
        return {
            "content": f"Error: All models failed. Last error: {last_error}",
            "model": "failed",
            "tokens_used": 0,
            "time_taken": 0,
            "error": last_error
        }
    
    def _call_model(
        self,
        model_config: Dict,
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: int
    ) -> Dict[str, Any]:
        """Call a specific model"""
        provider = model_config["provider"]
        model_name = model_config["model"]
        
        # Get API key
        api_key = self.secrets.get(f"{provider.upper()}_API_KEY")
        if not api_key:
            raise Exception(f"Missing API key for {provider}")
        
        start_time = time.time()
        
        # Prepare request
        request_params = {
            "model": model_name,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "api_key": api_key
        }
        
        # Special handling for different providers
        if provider == "gemini":
            request_params["model"] = f"gemini/{model_name}"
        elif provider == "groq":
            request_params["model"] = f"groq/{model_name}"
        elif provider == "mistral":
            request_params["model"] = f"mistral/{model_name}"
        
        # Make the call
        try:
            response = completion(**request_params)
            
            time_taken = time.time() - start_time
            
            # Extract response (type: ignore for litellm dynamic types)
            content = response.choices[0].message.content  # type: ignore
            
            # Safely extract token usage
            usage = getattr(response, 'usage', None)
            tokens_used = getattr(usage, 'total_tokens', 0) if usage else 0
            
            # Log usage
            self.cache.log_model_usage(
                provider=provider,
                model=model_name,
                tokens_used=tokens_used,
                request_time=time_taken,
                success=True
            )
            
            logger.info(f"✓ {provider} responded in {time_taken:.2f}s ({tokens_used} tokens)")
            
            return {
                "content": content,
                "model": f"{provider}/{model_name}",
                "tokens_used": tokens_used,
                "time_taken": round(time_taken, 3),
                "provider": provider
            }
        
        except Exception as e:
            # Log failed attempt
            self.cache.log_model_usage(
                provider=provider,
                model=model_name,
                tokens_used=0,
                request_time=time.time() - start_time,
                success=False
            )
            raise
    
    def _generate_cache_key(self, messages: List[Dict], temperature: float) -> str:
        """Generate cache key from request parameters"""
        import hashlib
        
        # Create deterministic string from messages
        messages_str = str(messages) + str(temperature)
        hash_obj = hashlib.md5(messages_str.encode())
        return f"chat_{hash_obj.hexdigest()}"
    
    def get_usage_stats(self, hours: int = 24) -> Dict:
        """Get usage statistics for all models"""
        return self.cache.get_model_stats(hours=hours)
    
    def stream_chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None
    ):
        """
        Stream chat responses (for future TUI/CLI implementation)
        Currently not implemented - use chat() instead
        """
        # TODO: Implement streaming for CLI/TUI
        raise NotImplementedError("Streaming not yet implemented")


# Global instance
_model_router = None

def get_model_router() -> ModelRouter:
    """Get global model router instance"""
    global _model_router
    if _model_router is None:
        _model_router = ModelRouter()
    return _model_router
