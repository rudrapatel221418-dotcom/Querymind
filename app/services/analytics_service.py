"""
Usage analytics service for QueryMind (Phase 14).

Purpose:
    Aggregates query audit logs from `querymind_app` to provide:
    - Total, successful, and failed query counts
    - Average execution time (ms)
    - Most frequently accessed tables
    - Daily query activity over time
"""

from collections import Counter
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import sessionmaker

from app.database.db_connection import AppSessionLocal
from app.database.models import QueryAuditLog


class AnalyticsService:
    """Computes query usage and performance metrics from QueryAuditLog."""

    def __init__(self, session_factory: sessionmaker = AppSessionLocal) -> None:
        self.session_factory = session_factory

    def get_summary(self, username: Optional[str] = None) -> Dict[str, Any]:
        """
        Compute analytics metrics. If `username` is provided, scopes to that user.
        """
        with self.session_factory() as db:
            query = db.query(QueryAuditLog)
            if username:
                query = query.filter(QueryAuditLog.user_id == username)
            logs: List[QueryAuditLog] = query.order_by(QueryAuditLog.created_at.asc()).all()

        total = len(logs)
        if total == 0:
            return {
                "total_queries": 0,
                "successful_queries": 0,
                "failed_queries": 0,
                "success_rate_pct": 0.0,
                "avg_execution_time_ms": 0.0,
                "most_frequently_accessed_tables": [],
                "query_activity_over_time": [],
            }

        successful = sum(1 for log in logs if log.success)
        failed = total - successful
        avg_ms = round(sum(log.execution_time_ms for log in logs) / total, 2)
        success_rate = round((successful / total) * 100, 1)

        table_counter: Counter = Counter()
        daily_counter: Counter = Counter()

        for log in logs:
            if log.referenced_tables:
                for tbl in log.referenced_tables.split(","):
                    clean_tbl = tbl.strip()
                    if clean_tbl:
                        table_counter[clean_tbl] += 1
            if log.created_at:
                day_str = log.created_at.strftime("%Y-%m-%d")
                daily_counter[day_str] += 1

        top_tables = [
            {"table": tbl, "count": cnt}
            for tbl, cnt in table_counter.most_common(10)
        ]
        activity = [
            {"date": day, "count": cnt}
            for day, cnt in sorted(daily_counter.items())
        ]

        return {
            "total_queries": total,
            "successful_queries": successful,
            "failed_queries": failed,
            "success_rate_pct": success_rate,
            "avg_execution_time_ms": avg_ms,
            "most_frequently_accessed_tables": top_tables,
            "query_activity_over_time": activity,
        }


analytics_service = AnalyticsService()
