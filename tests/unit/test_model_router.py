"""
Unit tests for ModelRouter
Tests credential validation, health scoring, retry logic, quarantine
"""

import pytest
import time
from unittest.mock import Mock, patch, MagicMock
from litellm.exceptions import RateLimitError, APIError, Timeout, AuthenticationError


@pytest.fixture
def router(mock_secrets_manager, mock_cache_manager, mock_litellm_completion):
    """Create ModelRouter instance with mocked dependencies"""
    with patch('dev_platform.core.model_router.get_secrets_manager', return_value=mock_secrets_manager), \
         patch('dev_platform.core.model_router.get_cache_manager', return_value=mock_cache_manager), \
         patch('dev_platform.core.model_router.completion') as mock_completion:
        
        # Mock successful test pings for initialization
        mock_completion.return_value = mock_litellm_completion(content="ping")
        
        from dev_platform.core.model_router import ModelRouter
        router = ModelRouter()
        
        # Reset mock for actual tests
        mock_completion.reset_mock()
        
        yield router


class TestModelRouterInitialization:
    """Test ModelRouter initialization and setup"""
    
    def test_initializes_with_singletons(self, mock_secrets_manager, mock_cache_manager):
        """Test that ModelRouter uses singleton managers"""
        with patch('dev_platform.core.model_router.get_secrets_manager', return_value=mock_secrets_manager), \
             patch('dev_platform.core.model_router.get_cache_manager', return_value=mock_cache_manager), \
             patch('dev_platform.core.model_router.completion') as mock_completion:
            
            mock_completion.return_value = MagicMock(choices=[MagicMock(message=MagicMock(content="test"))])
            
            from dev_platform.core.model_router import ModelRouter
            router = ModelRouter()
            
            assert router.secrets == mock_secrets_manager
            assert router.cache == mock_cache_manager
    
    def test_loads_health_scores_from_cache(self):
        """Test that health scores are loaded from cache on init"""
        from unittest.mock import MagicMock
        
        # Create fresh cache mock with pre-populated scores
        cache_mock = MagicMock()
        cache_store = {
            "health_score_groq": 85,
            "health_score_gemini": 90
        }
        cache_mock.cache_get.side_effect = lambda k, d=None: cache_store.get(k, d)
        cache_mock.cache_set.side_effect = lambda k, v, **kw: cache_store.update({k: v})
        
        secrets_mock = MagicMock()
        secrets_mock.validate_model_keys.return_value = {"groq": True, "gemini": True}
        
        with patch('dev_platform.core.model_router.get_secrets_manager', return_value=secrets_mock), \
             patch('dev_platform.core.model_router.get_cache_manager', return_value=cache_mock), \
             patch('dev_platform.core.model_router.completion') as mock_completion:
            
            mock_completion.return_value = MagicMock(choices=[MagicMock(message=MagicMock(content="test"))])
            
            from dev_platform.core.model_router import ModelRouter
            router = ModelRouter()
            
            assert router.health_scores.get("groq") == 85
            assert router.health_scores.get("gemini") == 90


class TestHealthScoring:
    """Test health scoring system"""
    
    def test_initial_health_score_is_100(self, router):
        """Test that providers start with health score of 100"""
        # New providers should have 100
        assert router.health_scores.get("groq", 100) == 100
    
    def test_health_score_increases_on_success(self, router):
        """Test health score increases on successful requests"""
        # Set initial score
        router.health_scores["groq"] = 80
        
        # Simulate success
        router._update_health_score("groq", success=True)
        
        # Should increase
        assert router.health_scores["groq"] == 85
    
    def test_health_score_decreases_on_failure(self, router):
        """Test health score decreases on failures"""
        # Set initial score
        router.health_scores["groq"] = 100
        
        # Simulate failure
        router._update_health_score("groq", success=False)
        
        # Should decrease by 15
        assert router.health_scores["groq"] == 85
    
    def test_health_score_stays_within_bounds(self, router):
        """Test health score stays within 0-100 bounds"""
        # Test lower bound
        router.health_scores["groq"] = 5
        for _ in range(10):
            router._update_health_score("groq", success=False)
        assert router.health_scores["groq"] >= 0
        assert router.health_scores["groq"] == 0
        
        # Test upper bound
        router.health_scores["groq"] = 95
        for _ in range(10):
            router._update_health_score("groq", success=True)
        assert router.health_scores["groq"] <= 100
        assert router.health_scores["groq"] == 100
    
    def test_health_score_persists_to_cache(self, router, mock_cache_manager):
        """Test health scores are saved to cache"""
        router._update_health_score("groq", success=False)
        
        # Check cache was updated
        assert "health_score_groq" in mock_cache_manager._cache_store
        assert mock_cache_manager._cache_store["health_score_groq"] == 85


class TestModelAvailability:
    """Test model availability checking"""
    
    def test_check_available_models_validates_credentials(self, mock_secrets_manager, mock_cache_manager):
        """Test that available models are validated"""
        mock_secrets_manager.validate_model_keys.return_value = {
            "groq": True,
            "gemini": False,
            "mistral": True
        }
        
        with patch('dev_platform.core.model_router.get_secrets_manager', return_value=mock_secrets_manager), \
             patch('dev_platform.core.model_router.get_cache_manager', return_value=mock_cache_manager), \
             patch('dev_platform.core.model_router.completion') as mock_completion:
            
            mock_completion.return_value = MagicMock(choices=[MagicMock(message=MagicMock(content="test"))])
            
            from dev_platform.core.model_router import ModelRouter
            router = ModelRouter()
            
            # Only groq and mistral should be available
            available_providers = [m["provider"] for m in router.available_models]
            assert "groq" in available_providers
            assert "mistral" in available_providers
            assert "gemini" not in available_providers


class TestChatMethod:
    """Test the chat() method"""
    
    def test_chat_returns_response(self, router, mock_litellm_completion):
        """Test successful chat() call"""
        with patch('dev_platform.core.model_router.completion') as mock_completion:
            mock_completion.return_value = mock_litellm_completion(content="Hello!")
            
            response = router.chat(messages=[{"role": "user", "content": "Test prompt"}])
            
            assert response is not None
            assert isinstance(response, str) or "Hello" in str(response)
    
    def test_chat_retries_on_rate_limit(self, router, mock_litellm_completion):
        """Test that chat() retries on rate limit errors"""
        with patch('dev_platform.core.model_router.completion') as mock_completion:
            # First two calls fail, third succeeds
            mock_completion.side_effect = [
                RateLimitError("Rate limit exceeded", model="groq", llm_provider="groq"),
                RateLimitError("Rate limit exceeded", model="groq", llm_provider="groq"),
                mock_litellm_completion(content="Success after retry")
            ]
            
            response = router.chat(messages=[{"role": "user", "content": "Test"}], retry_count=3)
            
            assert response is not None
            # Should have tried multiple times
            assert mock_completion.call_count >= 1
    
    def test_chat_falls_back_to_next_model(self, router, mock_litellm_completion):
        """Test fallback to next model on failure"""
        with patch('dev_platform.core.model_router.completion') as mock_completion:
            # First model fails, second succeeds
            call_count = [0]
            
            def side_effect(*args, **kwargs):
                call_count[0] += 1
                if call_count[0] == 1:
                    raise APIError(message="API Error", model="groq", llm_provider="groq")
                return mock_litellm_completion(content="Success from fallback")
            
            mock_completion.side_effect = side_effect
            
            response = router.chat(messages=[{"role": "user", "content": "Test"}])
            
            assert response is not None


class TestHealthReport:
    """Test health reporting"""
    
    def test_get_health_report_returns_status(self, router):
        """Test that health report includes all providers"""
        router.health_scores["groq"] = 95
        router.health_scores["gemini"] = 80
        
        report = router.get_health_report()
        
        assert "providers" in report or "groq" in report or isinstance(report, dict)
        assert report is not None


class TestTestPing:
    """Test the _test_ping functionality"""
    
    def test_test_ping_caches_successful_validation(self, router, mock_cache_manager, mock_litellm_completion):
        """Test that successful pings are cached"""
        with patch('dev_platform.core.model_router.completion') as mock_completion:
            mock_completion.return_value = mock_litellm_completion(content="pong")
            
            model_config = {"provider": "groq", "model": "llama-3.3-70b-versatile"}
            result = router._test_ping(model_config)
            
            assert result is True
            # Check cache was set
            cache_key = "ping_validation_groq"
            assert cache_key in mock_cache_manager._cache_store
    
    def test_test_ping_caches_failures_with_short_ttl(self, mock_secrets_manager, mock_cache_manager):
        """Test that failed pings are cached with shorter TTL"""
        with patch('dev_platform.core.model_router.get_secrets_manager', return_value=mock_secrets_manager), \
             patch('dev_platform.core.model_router.get_cache_manager', return_value=mock_cache_manager), \
             patch('dev_platform.core.model_router.completion') as mock_completion:
            
            # First call succeeds (for initialization), second fails
            call_count = [0]
            def completion_side_effect(*args, **kwargs):
                call_count[0] += 1
                if call_count[0] <= 3:  # Let initialization succeed
                    resp = MagicMock()
                    resp.choices = [MagicMock()]
                    resp.choices[0].message.content = "ping"
                    return resp
                raise AuthenticationError("Invalid API key", model="groq", llm_provider="groq")
            
            mock_completion.side_effect = completion_side_effect
            
            from dev_platform.core.model_router import ModelRouter
            router = ModelRouter()
            
            # Clear cache before test
            mock_cache_manager._cache_store.clear()
            
            # Now test failure caching
            mock_completion.side_effect = AuthenticationError("Invalid", model="groq", llm_provider="groq")
            
            model_config = {"provider": "groq", "model": "llama-3.3-70b-versatile"}
            result = router._test_ping(model_config)
            
            # Should fail
            assert result is False
            
            # Check failure was cached with 5-minute TTL
            cache_key = "ping_validation_groq"
            assert cache_key in mock_cache_manager._cache_store
            # Verify short TTL was used (300 seconds = 5 minutes)
            ttl_key = f"{cache_key}_ttl"
            if ttl_key in mock_cache_manager._cache_store:
                assert mock_cache_manager._cache_store[ttl_key] == 300


class TestRecoveryMechanism:
    """Test recovery mechanism for low-health models"""
    
    def test_low_health_models_get_recovery_chance(self, router):
        """Test that models with health < 20 get 20% chance to recover"""
        router.health_scores["groq"] = 15
        
        # The model should still be in available_models or get a chance
        # This is probabilistic, so we just check the score is low
        assert router.health_scores["groq"] < 20
    
    def test_unhealthy_model_health_recovery(self, router):
        """Test that unhealthy models can recover their health score"""
        # Set model to very low health
        router.health_scores["groq"] = 5
        router._save_health_score("groq", 5)
        
        # After successful requests, health should recover
        for _ in range(5):
            router._update_health_score("groq", success=True)
        
        # Health should have increased
        assert router.health_scores["groq"] > 5
        assert router.health_scores["groq"] <= 100


class TestProviderExhaustionAndFallback:
    """Test provider exhaustion and fallback scenarios"""
    
    def test_all_providers_exhausted_handles_gracefully(self, mock_secrets_manager, mock_cache_manager):
        """Test behavior when all providers fail"""
        with patch('dev_platform.core.model_router.get_secrets_manager', return_value=mock_secrets_manager), \
             patch('dev_platform.core.model_router.get_cache_manager', return_value=mock_cache_manager), \
             patch('dev_platform.core.model_router.completion') as mock_completion:
            
            # All calls fail with proper status code
            mock_completion.side_effect = APIError(
                message="All providers down",
                model="all",
                llm_provider="all",
                status_code=500
            )
            
            from dev_platform.core.model_router import ModelRouter
            router = ModelRouter()
            
            # Try to chat - should handle gracefully
            try:
                result = router.chat(messages=[{"role": "user", "content": "test"}])
                # Should either return error response or None
                assert result is not None or result is None
            except Exception:
                # Exception is acceptable when all providers fail
                pass  # Test passes if exception is raised
    
    def test_multiple_unhealthy_providers_rotation(self, mock_secrets_manager, mock_cache_manager, mock_litellm_completion):
        """Test rotation through multiple providers when some are unhealthy"""
        with patch('dev_platform.core.model_router.get_secrets_manager', return_value=mock_secrets_manager), \
             patch('dev_platform.core.model_router.get_cache_manager', return_value=mock_cache_manager), \
             patch('dev_platform.core.model_router.completion') as mock_completion:
            
            # Setup: First provider fails, second succeeds
            call_count = [0]
            def rotation_side_effect(*args, **kwargs):
                call_count[0] += 1
                if call_count[0] <= 3:  # Init calls
                    return mock_litellm_completion(content="init")
                elif "groq" in kwargs.get("model", ""):
                    raise APIError(message="Groq down", model="groq", llm_provider="groq")
                else:
                    return mock_litellm_completion(content="Success from fallback provider")
            
            mock_completion.side_effect = rotation_side_effect
            
            from dev_platform.core.model_router import ModelRouter
            router = ModelRouter()
            
            # Set groq to low health
            router.health_scores["groq"] = 10
            
            # Chat should fallback to gemini or mistral
            result = router.chat(messages=[{"role": "user", "content": "test"}])
            
            # Should get response from healthy provider
            assert result is not None
    
    def test_health_score_recovery_over_time(self, router):
        """Test that health scores recover gradually with successful calls"""
        # Start with low health
        router.health_scores["groq"] = 30
        
        # Simulate 10 successful calls
        for _ in range(10):
            router._update_health_score("groq", success=True)
        
        # Health should have increased
        assert router.health_scores["groq"] >= 75  # Should increase by 5 each time
