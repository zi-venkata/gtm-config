"""
Basic metrics collection for batch operations
"""
import time
from typing import Dict, Any
from datetime import datetime

# Simple in-memory metrics (in production, use Prometheus or similar)
class BatchMetrics:
    def __init__(self):
        self.batch_jobs_created = 0
        self.batch_jobs_completed = 0
        self.batch_jobs_failed = 0
        self.batch_jobs_retried = 0
        self.active_jobs = 0
        self.job_durations = []
        self.error_counts = {}
        self.last_reset = datetime.now()
    
    def increment_jobs_created(self, count: int = 1):
        """Increment created jobs counter"""
        self.batch_jobs_created += count
    
    def increment_jobs_completed(self, count: int = 1):
        """Increment completed jobs counter"""
        self.batch_jobs_completed += count
        self.active_jobs = max(0, self.active_jobs - count)
    
    def increment_jobs_failed(self, count: int = 1):
        """Increment failed jobs counter"""
        self.batch_jobs_failed += count
        self.active_jobs = max(0, self.active_jobs - count)
    
    def increment_jobs_retried(self, count: int = 1):
        """Increment retried jobs counter"""
        self.batch_jobs_retried += count
    
    def increment_active_jobs(self, count: int = 1):
        """Increment active jobs counter"""
        self.active_jobs += count
    
    def record_job_duration(self, duration: float):
        """Record job duration"""
        self.job_durations.append(duration)
        # Keep only last 1000 durations
        if len(self.job_durations) > 1000:
            self.job_durations = self.job_durations[-1000:]
    
    def record_error(self, error_type: str):
        """Record error occurrence"""
        self.error_counts[error_type] = self.error_counts.get(error_type, 0) + 1
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get current metrics"""
        avg_duration = sum(self.job_durations) / len(self.job_durations) if self.job_durations else 0
        
        return {
            "batch_jobs_created": self.batch_jobs_created,
            "batch_jobs_completed": self.batch_jobs_completed,
            "batch_jobs_failed": self.batch_jobs_failed,
            "batch_jobs_retried": self.batch_jobs_retried,
            "active_jobs": self.active_jobs,
            "average_job_duration": round(avg_duration, 2),
            "success_rate": round(self.batch_jobs_completed / max(1, self.batch_jobs_created) * 100, 2),
            "error_counts": self.error_counts,
            "last_reset": self.last_reset.isoformat()
        }
    
    def reset_metrics(self):
        """Reset all metrics"""
        self.batch_jobs_created = 0
        self.batch_jobs_completed = 0
        self.batch_jobs_failed = 0
        self.batch_jobs_retried = 0
        self.active_jobs = 0
        self.job_durations = []
        self.error_counts = {}
        self.last_reset = datetime.now()

# Global metrics instance
batch_metrics = BatchMetrics()
