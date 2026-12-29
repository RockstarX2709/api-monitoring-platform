from collections import Counter, defaultdict
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import utc_now
from app.models.models import MonitorEndpoint
from app.models.schemas import (
    AnalyticsOverviewResponse,
    AvailabilityTrendPoint,
    DashboardSummary,
    EndpointComparisonItem,
    EndpointDetailResponse,
    EndpointResponse,
    HealthCheckLogItem,
    IncidentResponse,
    LatencyBucketItem,
    LatencyPoint,
    StatusDistributionItem,
)
from app.repositories.analytics_repo import AnalyticsRepository, percentile
from app.repositories.endpoint_repo import EndpointRepository
from app.repositories.incident_repo import IncidentRepository


class AnalyticsService:
    """Computes real-time and historical observability metrics without dummy data."""

    @staticmethod
    def to_endpoint_response(endpoint: MonitorEndpoint) -> EndpointResponse:
        resp = EndpointResponse.model_validate(endpoint)
        resp.request_headers = EndpointRepository.parse_headers(endpoint)
        return resp

    async def get_dashboard_summary(
        self,
        db: AsyncSession,
        user_id: str,
    ) -> DashboardSummary:
        counts = await AnalyticsRepository.get_user_summary_counts(db, user_id)
        return DashboardSummary(**counts)  # type: ignore[arg-type]

    async def get_endpoint_detail(
        self,
        db: AsyncSession,
        endpoint: MonitorEndpoint,
        hours: int = 24,
    ) -> EndpointDetailResponse:
        since = utc_now() - timedelta(hours=hours)
        logs = await AnalyticsRepository.get_endpoint_window_logs(
            db, endpoint.id, since, max_points=500
        )

        latency_history: list[LatencyPoint] = []
        valid_latencies: list[float] = []
        status_counter: Counter[str] = Counter()
        successful = 0
        failed = 0

        for log in logs:
            if log.is_success:
                successful += 1
            else:
                failed += 1
            status_key = str(log.status_code) if log.status_code is not None else log.failure_category.value
            status_counter[status_key] += 1

            lat = float(log.response_time_ms or 0.0)
            if log.response_time_ms is not None:
                valid_latencies.append(float(log.response_time_ms))

            latency_history.append(
                LatencyPoint(
                    timestamp=log.timestamp.strftime("%H:%M:%S"),
                    iso_timestamp=log.timestamp,
                    latency_ms=round(lat, 2),
                    dns_time_ms=log.dns_time_ms,
                    connect_time_ms=log.connect_time_ms,
                    ttfb_ms=log.ttfb_ms,
                    status_code=log.status_code,
                    is_success=log.is_success,
                )
            )

        sorted_lat = sorted(valid_latencies)
        total = len(logs)
        uptime_pct = round((successful / total) * 100.0, 2) if total > 0 else endpoint.uptime_percentage_24h

        # Latency distribution buckets
        buckets = {
            "<50ms": 0,
            "50-150ms": 0,
            "150-300ms": 0,
            "300-1000ms": 0,
            ">1000ms": 0,
        }
        for lat_val in valid_latencies:
            if lat_val < 50:
                buckets["<50ms"] += 1
            elif lat_val < 150:
                buckets["50-150ms"] += 1
            elif lat_val < 300:
                buckets["150-300ms"] += 1
            elif lat_val <= 1000:
                buckets["300-1000ms"] += 1
            else:
                buckets[">1000ms"] += 1

        recent_logs, _ = await AnalyticsRepository.get_endpoint_logs_paginated(
            db, endpoint.id, page=1, page_size=15
        )
        recent_incidents_rows = await IncidentRepository.list_for_endpoint(db, endpoint.id, limit=10)

        endpoint_resp = self.to_endpoint_response(endpoint)
        endpoint_resp.recent_logs = [HealthCheckLogItem.model_validate(item) for item in recent_logs]

        return EndpointDetailResponse(
            endpoint=endpoint_resp,
            latency_history=latency_history,
            uptime_percentage=uptime_pct,
            total_checks=total,
            successful_checks=successful,
            failed_checks=failed,
            avg_latency_ms=round(sum(sorted_lat) / len(sorted_lat), 1) if sorted_lat else 0.0,
            min_latency_ms=round(sorted_lat[0], 1) if sorted_lat else 0.0,
            max_latency_ms=round(sorted_lat[-1], 1) if sorted_lat else 0.0,
            p50_latency_ms=round(percentile(sorted_lat, 50), 1),
            p95_latency_ms=round(percentile(sorted_lat, 95), 1),
            p99_latency_ms=round(percentile(sorted_lat, 99), 1),
            status_distribution=[
                StatusDistributionItem(status_code=k, count=v)
                for k, v in status_counter.most_common(10)
            ],
            latency_distribution=[
                LatencyBucketItem(range_label=k, count=v) for k, v in buckets.items()
            ],
            recent_incidents=[
                IncidentResponse(
                    **{
                        **IncidentResponse.model_validate(inc).model_dump(),
                        "endpoint_name": endpoint.name,
                        "endpoint_url": endpoint.url,
                    }
                )
                for inc in recent_incidents_rows
            ],
        )

    async def get_analytics_overview(
        self,
        db: AsyncSession,
        user_id: str,
        hours: int = 24,
    ) -> AnalyticsOverviewResponse:
        summary = await self.get_dashboard_summary(db, user_id)
        since = utc_now() - timedelta(hours=hours)

        endpoints, _ = await EndpointRepository.list_for_user(db, user_id, page=1, page_size=200)
        window_rows = await AnalyticsRepository.get_user_window_logs(db, user_id, since, max_rows=5000)

        # Group by time bucket (hourly for <=48h, 6-hour for >48h)
        bucket_minutes = 60 if hours <= 48 else 360
        bucket_map: dict[str, list] = defaultdict(list)
        ep_logs: dict[str, list] = defaultdict(list)
        status_counter: Counter[str] = Counter()

        for log, _ep_name in window_rows:
            ts = log.timestamp
            minute_slot = (ts.hour * 60 + ts.minute) // bucket_minutes * bucket_minutes
            slot_hour = minute_slot // 60
            slot_min = minute_slot % 60
            bucket_label = (
                ts.strftime(f"%m/%d {slot_hour:02d}:{slot_min:02d}")
                if hours > 24
                else f"{slot_hour:02d}:{slot_min:02d}"
            )
            bucket_map[bucket_label].append(log)
            ep_logs[log.endpoint_id].append(log)
            status_key = str(log.status_code) if log.status_code is not None else log.failure_category.value
            status_counter[status_key] += 1

        trends: list[AvailabilityTrendPoint] = []
        for bucket_label, items in bucket_map.items():
            total = len(items)
            succ = sum(1 for i in items if i.is_success)
            lats = sorted([float(i.response_time_ms) for i in items if i.response_time_ms is not None])
            trends.append(
                AvailabilityTrendPoint(
                    bucket=bucket_label,
                    uptime_pct=round((succ / total) * 100.0, 2) if total else 100.0,
                    avg_latency_ms=round(sum(lats) / len(lats), 1) if lats else 0.0,
                    p95_latency_ms=round(percentile(lats, 95), 1) if lats else 0.0,
                    total_checks=total,
                    failed_checks=total - succ,
                )
            )

        # Incident counts per endpoint
        inc_rows, _ = await IncidentRepository.list_for_user(db, user_id, page=1, page_size=500)
        ep_inc_counts: Counter[str] = Counter(inc.endpoint_id for inc, _, _ in inc_rows)

        comparison: list[EndpointComparisonItem] = []
        for ep in endpoints:
            logs_for_ep = ep_logs.get(ep.id, [])
            lats = sorted([float(i.response_time_ms) for i in logs_for_ep if i.response_time_ms is not None])
            comparison.append(
                EndpointComparisonItem(
                    endpoint_id=ep.id,
                    name=ep.name,
                    current_status=ep.current_status,
                    uptime_24h=ep.uptime_percentage_24h,
                    avg_latency_ms=round(sum(lats) / len(lats), 1)
                    if lats
                    else round(ep.last_latency_ms or 0.0, 1),
                    p95_latency_ms=round(percentile(lats, 95), 1) if lats else 0.0,
                    total_checks=len(logs_for_ep),
                    incident_count=ep_inc_counts.get(ep.id, 0),
                )
            )

        return AnalyticsOverviewResponse(
            summary=summary,
            trends=trends,
            endpoint_comparison=comparison,
            status_distribution=[
                StatusDistributionItem(status_code=k, count=v)
                for k, v in status_counter.most_common(12)
            ],
        )


analytics_service = AnalyticsService()
