"""
Unit tests for ModelRouter
Tests credential validation, health scoring, retry logic, quarantine
"""

import pytest
import time
from unittest.mock import Mock, patch, MagicMock
from dev_platform.core.model_router import ModelRouter


@pytest.fixture
def router(test_db_path, test_cache_path, mock_env_vars):
    """Create ModelRouter instance for testing"""
    router = ModelRouter(db_path=test_db_path, cache_dir=test_cache_path)
    return router


class TestCredentialValidation:
    """Test credential validation functionality"""
    
    def test_valid_credentials_accepted(self, router):
        """Test that valid credentials are accepted"""
        # Mock successful API ping
        with patch.object(router, '_ping_provider', return_value=True):
            result = router.validate_provider_credentials("groq")
            assert result is True
    
    def test_invalid_credentials_rejected(self, router):
        """Test that invalid credentials are rejected and quarantined"""
        # Mock failed API ping
        with patch.object(router, '_ping_provider', return_value=False):
            result = router.validate_provider_credentials("groq")
            assert result is False
            
            # Check quarantine status
            status = router.get_provider_status("groq")
            assert status.get("quarantined") is True
    
    def test_quarantine_duration(self, router):
        """Test that quarantine lasts for configured duration"""
        with patch.object(router, '_ping_provider', return_value=False):
            router.validate_provider_credentials("groq")
            
            # Should be quarantined
            assert router.is_provider_quarantined("groq") is True
            
            # Manually advance time (in real scenario, wait 5 minutes)
            # For testing, we can modify the quarantine_until timestamp
            router.quarantine_until.pop("groq", None)
            
            # Should no longer be quarantined
            assert router.is_provider_quarantined("groq") is False


class TestHealthScoring:
    """Test health scoring system"""
    
    def test_initial_health_score(self, router):
        """Test that providers start with health score of 100"""
        status = router.get_provider_status("groq")
        assert status.get("health_score") == 100
    
    def test_health_score_decrease_on_failure(self, router):
        """Test health score decreases on failures"""
        initial_score = router.provider_health.get("groq", 100)
        
        # Simulate failure
        with patch.object(router, 'ask', side_effect=Exception("API error")):
            try:
                router.ask(messages=[{"role": "user", "content": "test"}])
            except:
                pass
        
        # Health should decrease
        new_score = router.provider_health.get("groq", 100)
        assert new_score < initial_score
    
    def test_health_score_recovery(self, router):
        """Test health score recovers on successful requests"""
        # First decrease health
        router.provider_health["groq"] = 50
        
        # Mock successful request
        with patch.object(router, 'ask', return_value={"content": "success", "provider": "groq"}):
            router.ask(messages=[{"role": "user", "content": "test"}])
        
        # Health should increase
        assert router.provider_health.get("groq", 50) > 50
    
    def test_health_score_bounds(self, router):
        """Test health score stays within 0-100 bounds"""
        # Test lower bound
        router.provider_health["groq"] = 10
        for _ in range(20):
            router._update_health("groq", success=False)
        assert router.provider_health["groq"] >= 0
        
        # Test upper bound
        router.provider_health["groq"] = 90
        for _ in range(20):
            router._update_health("groq", success=True)
        assert router.provider_health["groq"] <= 100


class TestRetryLogic:
    """Test retry logic with backoff and jitter"""
    
    def test_retry_on_transient_errors(self, router):
        """Test that transient errors trigger retries"""
        call_count = 0
        
        def mock_ask_failing_then_success(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception("Temporary error")
            return {"content": "success", "provider": "groq"}
        
        with patch.object(router.litellm, 'completion', side_effect=mock_ask_failing_then_success):
            result = router.ask(messages=[{"role": "user", "content": "test"}], max_retries=3)
            
            # Should succeed after retries
            assert result["content"] == "success"
            assert call_count == 3
    
    def test_max_retries_respected(self, router):
        """Test that max retries limit is respected"""
        with patch.object(router.litellm, 'completion', side_effect=Exception("Permanent error")):
            with pytest.raises(Exception):
                router.ask(messages=[{"role": "user", "content": "test"}], max_retries=2)
    
    def test_backoff_increases_delay(self, router):
        """Test that backoff delay increases with each retry"""
        delays = []
        
        def mock_sleep(duration):
            delays.append(duration)
        
        with patch('time.sleep', side_effect=mock_sleep):
            with patch.object(router.litellm, 'completion', side_effect=Exception("Error")):
                try:
                    router.ask(messages=[{"role": "user", "content": "test"}], max_retries=3)
                except:
                    pass
        
        # Delays should increase (with jitter, so approximately)
        if len(delays) >= 2:
            assert delays[1] > delays[0]


class TestProviderSelection:
    """Test provider selection and fallback"""
    
    def test_selects_healthy_provider(self, router):
        """Test that router selects healthiest provider"""
        # Set different health scores
        router.provider_health["groq"] = 100
        router.provider_health["gemini"] = 50
        router.provider_health["mistral"] = 70
        
        selected = router._select_best_provider()
        assert selected == "groq"
    
    def test_skips_quarantined_providers(self, router):
        """Test that quarantined providers are skipped"""
        router.provider_health["groq"] = 100
        router.quarantine_until["groq"] = time.time() + 300  # Quarantine for 5 minutes
        
        selected = router._select_best_provider()
        assert selected != "groq"
    
    def test_fallback_on_provider_failure(self, router):
        """Test fallback to alternative provider on failure"""
        with patch.object(router.litellm, 'completion') as mock_completion:
            # First provider fails, second succeeds
            mock_completion.side_effect = [
                Exception("Provider 1 error"),
                MagicMock(choices=[MagicMock(message=MagicMock(content="success"))])
            ]
            
            result = router.ask(
                messages=[{"role": "user", "content": "test"}],
                preferred_provider="groq"
            )
            
            # Should succeed with fallback
            assert result["content"] == "success"


class TestCaching:
    """Test caching functionality"""
    
    def test_cache_hit_returns_cached_result(self, router):
        """Test that cache hit returns cached result without API call"""
        messages = [{"role": "user", "content": "test question"}]
        
        # First call - should hit API
        with patch.object(router.litellm, 'completion') as mock_completion:
            mock_completion.return_value = MagicMock(
                choices=[MagicMock(message=MagicMock(content="cached response"))]
            )
            
            result1 = router.ask(messages=messages, use_cache=True)
            assert mock_completion.call_count == 1
        
        # Second call - should use cache
        with patch.object(router.litellm, 'completion') as mock_completion:
            result2 = router.ask(messages=messages, use_cache=True)
            assert mock_completion.call_count == 0  # No API call
            assert result2["content"] == result1["content"]
    
    def test_cache_disabled_when_requested(self, router):
        """Test that cache can be disabled"""
        messages = [{"role": "user", "content": "test question"}]
        
        with patch.object(router.litellm, 'completion') as mock_completion:
            mock_completion.return_value = MagicMock(
                choices=[MagicMock(message=MagicMock(content="response"))]
            )
            
            # Both calls should hit API
            router.ask(messages=messages, use_cache=False)
            router.ask(messages=messages, use_cache=False)
            
            assert mock_completion.call_count == 2


class TestObservability:
    """Test observability features"""
    
    def test_get_provider_status(self, router):
        """Test getting provider status"""
        status = router.get_provider_status("groq")
        
        assert "health_score" in status
        assert "quarantined" in status
        assert "total_requests" in status
        assert "failed_requests" in status
    
    def test_get_all_stats(self, router):
        """Test getting all provider statistics"""
        stats = router.get_stats()
        
        assert "providers" in stats
        assert "groq" in stats["providers"]
        assert "gemini" in stats["providers"]
        assert "mistral" in stats["providers"]
