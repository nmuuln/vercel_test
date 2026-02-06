"""Token usage tracking for OpenAI API calls."""

import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class TokenUsage:
    """Single API call token usage."""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    model: str = ""
    timestamp: str = ""
    function_name: str = ""


@dataclass
class TokenTracker:
    """Tracks token usage across multiple API calls."""
    calls: list = field(default_factory=list)
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0

    def record(
        self,
        response: Any,
        model: str = "",
        function_name: str = "",
    ) -> Optional[TokenUsage]:
        """
        Record token usage from an OpenAI response.

        Args:
            response: OpenAI ChatCompletion response
            model: Model name used
            function_name: Name of the calling function

        Returns:
            TokenUsage object or None if no usage data
        """
        # OpenAI response structure
        usage = getattr(response, 'usage', None)
        if not usage:
            return None

        usage_data = TokenUsage(
            prompt_tokens=getattr(usage, 'prompt_tokens', 0) or 0,
            completion_tokens=getattr(usage, 'completion_tokens', 0) or 0,
            total_tokens=getattr(usage, 'total_tokens', 0) or 0,
            model=model or getattr(response, 'model', ''),
            timestamp=datetime.now().isoformat(),
            function_name=function_name,
        )

        self.calls.append(usage_data)
        self.total_prompt_tokens += usage_data.prompt_tokens
        self.total_completion_tokens += usage_data.completion_tokens
        self.total_tokens += usage_data.total_tokens

        return usage_data

    def get_summary(self) -> Dict[str, Any]:
        """Get summary of all tracked usage."""
        return {
            "total_calls": len(self.calls),
            "total_prompt_tokens": self.total_prompt_tokens,
            "total_completion_tokens": self.total_completion_tokens,
            "total_tokens": self.total_tokens,
            "by_function": self._group_by_function(),
        }

    def _group_by_function(self) -> Dict[str, Dict[str, int]]:
        """Group usage by function name."""
        by_func: Dict[str, Dict[str, int]] = {}
        for call in self.calls:
            fname = call.function_name or "unknown"
            if fname not in by_func:
                by_func[fname] = {"calls": 0, "tokens": 0}
            by_func[fname]["calls"] += 1
            by_func[fname]["tokens"] += call.total_tokens
        return by_func

    def print_summary(self) -> None:
        """Print a formatted summary to console."""
        print("\n" + "=" * 60)
        print("TOKEN USAGE SUMMARY")
        print("=" * 60)
        print(f"Total API calls: {len(self.calls)}")
        print(f"Total tokens used: {self.total_tokens:,}")
        print(f"  - Prompt tokens: {self.total_prompt_tokens:,}")
        print(f"  - Completion tokens: {self.total_completion_tokens:,}")
        print()

        if self.calls:
            print("By function:")
            for fname, stats in self._group_by_function().items():
                print(f"  {fname}: {stats['calls']} calls, {stats['tokens']:,} tokens")

        print("=" * 60)


# Global tracker instance
_global_tracker: Optional[TokenTracker] = None


def get_tracker() -> TokenTracker:
    """Get or create global token tracker."""
    global _global_tracker
    if _global_tracker is None:
        _global_tracker = TokenTracker()
    return _global_tracker


def reset_tracker() -> None:
    """Reset the global tracker."""
    global _global_tracker
    _global_tracker = TokenTracker()


def log_usage(
    response: Any,
    model: str = "",
    function_name: str = "",
    log_level: int = logging.INFO,
) -> Optional[TokenUsage]:
    """
    Log token usage from an OpenAI response.

    Args:
        response: OpenAI ChatCompletion response
        model: Model name
        function_name: Calling function name
        log_level: Logging level

    Returns:
        TokenUsage or None
    """
    tracker = get_tracker()
    usage = tracker.record(response, model, function_name)

    if usage:
        logger.log(
            log_level,
            f"[{function_name}] Tokens: {usage.total_tokens:,} "
            f"(prompt: {usage.prompt_tokens:,}, completion: {usage.completion_tokens:,})"
        )

    return usage
