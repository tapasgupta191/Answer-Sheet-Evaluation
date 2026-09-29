# src/utils/toon_monitoring.py
"""
TOON monitoring and metrics tracking.
"""

import json
from datetime import datetime
from typing import Dict, Any, Optional
from src import logger


class TOONMetrics:
    """Track TOON compression metrics across agent invocations."""
    
    def __init__(self):
        self.invocations = []
        self.total_original_tokens = 0
        self.total_compressed_tokens = 0
        self.total_savings = 0
    
    def log_invocation(
        self,
        agent_type: str,
        session_id: str,
        original_tokens: int,
        compressed_tokens: int,
        openai_tokens: Dict[str, int],
    ) -> None:
        """Log a single agent invocation with TOON metrics."""
        savings = original_tokens - compressed_tokens
        reduction_pct = (savings / original_tokens * 100) if original_tokens > 0 else 0
        
        record = {
            "timestamp": datetime.utcnow().isoformat(),
            "agent_type": agent_type,
            "session_id": session_id,
            "original_tokens": original_tokens,
            "compressed_tokens": compressed_tokens,
            "token_savings": savings,
            "reduction_percent": round(reduction_pct, 2),
            "openai_tokens": openai_tokens,
        }
        
        self.invocations.append(record)
        self.total_original_tokens += original_tokens
        self.total_compressed_tokens += compressed_tokens
        self.total_savings += savings
        
        logger.info(f"✅ TOON Metrics logged: {agent_type} | {session_id}")
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary statistics."""
        if not self.total_original_tokens:
            return {}
        
        total_reduction_pct = (self.total_savings / self.total_original_tokens * 100)
        total_cost_savings = (self.total_savings / 1000) * 0.00015  # GPT-4o Mini pricing
        
        return {
            "total_invocations": len(self.invocations),
            "total_original_tokens": self.total_original_tokens,
            "total_compressed_tokens": self.total_compressed_tokens,
            "total_token_savings": self.total_savings,
            "total_reduction_percent": round(total_reduction_pct, 2),
            "total_cost_savings": round(total_cost_savings, 6),
            "average_reduction_percent": round(total_reduction_pct / len(self.invocations), 2) if self.invocations else 0,
        }
    
    def print_summary(self) -> None:
        """Print summary to logger."""
        summary = self.get_summary()
        if not summary:
            return
        
        logger.info("=" * 70)
        logger.info("📈 TOON METRICS SUMMARY:")
        logger.info(f"  Total invocations:      {summary['total_invocations']}")
        logger.info(f"  Original tokens:        {summary['total_original_tokens']:,}")
        logger.info(f"  Compressed tokens:      {summary['total_compressed_tokens']:,}")
        logger.info(f"  Total savings:          {summary['total_token_savings']:,}")
        logger.info(f"  Reduction %:            {summary['total_reduction_percent']:.2f}%")
        logger.info(f"  Cost savings:           ${summary['total_cost_savings']:.6f}")
        logger.info(f"  Avg reduction/call:     {summary['average_reduction_percent']:.2f}%")
        logger.info("=" * 70)


# Global metrics instance
metrics = TOONMetrics()


def record_toon_metrics(
    agent_type: str,
    session_id: str,
    toon_stats: Dict[str, Any],
    openai_tokens: Dict[str, int],
) -> None:
    """Record TOON metrics for an agent invocation."""
    metrics.log_invocation(
        agent_type=agent_type,
        session_id=session_id,
        original_tokens=toon_stats.get("original_tokens", 0),
        compressed_tokens=toon_stats.get("compressed_tokens", 0),
        openai_tokens=openai_tokens,
    )


def get_toon_metrics_summary() -> Dict[str, Any]:
    """Get current TOON metrics summary."""
    return metrics.get_summary()