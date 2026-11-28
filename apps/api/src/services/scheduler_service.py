from datetime import datetime, timedelta, timezone, date
import logging
import random
from typing import Any, Dict, Optional, Union
import uuid
import zoneinfo

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session
from src.models.location import Location
from src.models.reply import Reply
from src.models.tenant import Tenant
from src.models.types import ReplyStatus

logger = logging.getLogger(__name__)


def _get_timezone(tz_name: Optional[str]) -> zoneinfo.ZoneInfo:
    """Safely obtain ZoneInfo, falling back to UTC on unknown timezone names."""
    if not tz_name:
        return zoneinfo.ZoneInfo("UTC")
    try:
        return zoneinfo.ZoneInfo(tz_name)
    except Exception:
        logger.warning("Unrecognized timezone '%s', defaulting to UTC", tz_name)
        return zoneinfo.ZoneInfo("UTC")


class SchedulerService:
    """
    Human-timing scheduler engine:
    1. Computes randomized publish delay window (min_delay_hours to max_delay_hours).
    2. Constrains publishing to tenant local active hours (e.g. 08:00 to 21:00).
       Shifts outside hours (overnight/evening) to next available active morning window.
    3. Enforces location daily reply cap (default 50) and burst limit (max 5 per 10 minutes).
    """

    @staticmethod
    def extract_policy(tenant: Optional[Tenant]) -> Dict[str, Any]:
        """Extract policy values with safe fallbacks."""
        settings = (tenant.settings or {}) if tenant else {}
        
        # Mode (supports both 'mode' and 'publishing_policy' keys)
        mode = settings.get("mode") or settings.get("publishing_policy") or "auto_all"

        # Delays in hours
        min_delay = float(
            settings.get("min_delay_hours", settings.get("delay_window_hours_min", 1.0))
        )
        max_delay = float(
            settings.get("max_delay_hours", settings.get("delay_window_hours_max", 8.0))
        )
        if max_delay < min_delay:
            max_delay = min_delay

        # Active hours (e.g. 8 to 21)
        raw_start = settings.get("active_hours_start", 8)
        if isinstance(raw_start, str):
            raw_start = int(raw_start.split(":")[0])
        raw_end = settings.get("active_hours_end", 21)
        if isinstance(raw_end, str):
            raw_end = int(raw_end.split(":")[0])

        active_start = max(0, min(23, int(raw_start)))
        active_end = max(1, min(24, int(raw_end)))
        if active_end <= active_start:
            active_end = min(24, active_start + 1)

        # Caps
        daily_cap = int(settings.get("daily_reply_cap", 50))
        burst_limit = int(settings.get("burst_limit", settings.get("burst_limit_10min", 5)))

        return {
            "mode": mode,
            "min_delay_hours": min_delay,
            "max_delay_hours": max_delay,
            "active_hours_start": active_start,
            "active_hours_end": active_end,
            "daily_reply_cap": daily_cap,
            "burst_limit": burst_limit,
        }

    def calculate_scheduled_time(
        self,
        db: Session,
        tenant: Tenant,
        location: Location,
        reference_time: Optional[datetime] = None,
        force_delay_seconds: Optional[float] = None,
    ) -> datetime:
        """
        Calculate the next valid scheduled publication timestamp for a reply:
        - Adds randomized delay between min_delay and max_delay hours.
        - Checks local tenant active hours; shifts outside times to next active window morning.
        - Enforces daily cap: if limit reached, rolls to following day.
        - Enforces burst limit: max N replies within any 10-minute window.
        """
        policy = self.extract_policy(tenant)
        tz = _get_timezone((tenant.timezone if tenant else None) or (location.timezone if location else None))

        # 1. Base time
        if reference_time is None:
            now_utc = datetime.now(timezone.utc)
        else:
            now_utc = reference_time
            if now_utc.tzinfo is None:
                now_utc = now_utc.replace(tzinfo=timezone.utc)

        # 2. Add randomized delay
        min_sec = policy["min_delay_hours"] * 3600.0
        max_sec = policy["max_delay_hours"] * 3600.0
        if force_delay_seconds is not None:
            delay_sec = force_delay_seconds
        else:
            delay_sec = random.uniform(min_sec, max_sec)

        candidate_utc = now_utc + timedelta(seconds=delay_sec)

        # 3. Constrain to Local Active Hours
        start_hour = policy["active_hours_start"]
        end_hour = policy["active_hours_end"]

        def _shift_to_active_hours(dt_utc: datetime) -> datetime:
            local_dt = dt_utc.astimezone(tz)
            cur_hour = local_dt.hour + (local_dt.minute / 60.0)

            if cur_hour < start_hour:
                # Early morning before start: shift to random time in morning active window
                window_span = min(1.5, max(0.5, (end_hour - start_hour) / 2))
                morning_offset = random.uniform(0, window_span * 3600)
                shifted_local = datetime(
                    local_dt.year, local_dt.month, local_dt.day, start_hour, 0, 0, tzinfo=tz
                ) + timedelta(seconds=morning_offset)
                return shifted_local.astimezone(timezone.utc)

            if cur_hour >= end_hour:
                # At or past end hour: shift to next day's morning active window
                next_day = local_dt.date() + timedelta(days=1)
                window_span = min(1.5, max(0.5, (end_hour - start_hour) / 2))
                morning_offset = random.uniform(0, window_span * 3600)
                shifted_local = datetime(
                    next_day.year, next_day.month, next_day.day, start_hour, 0, 0, tzinfo=tz
                ) + timedelta(seconds=morning_offset)
                return shifted_local.astimezone(timezone.utc)

            return dt_utc

        candidate_utc = _shift_to_active_hours(candidate_utc)

        # 4. Check Daily Reply Cap for Location
        daily_cap = policy["daily_reply_cap"]
        max_cap_loops = 30  # Guard against infinite loops

        for _ in range(max_cap_loops):
            candidate_local = candidate_utc.astimezone(tz)
            start_of_day_local = datetime(
                candidate_local.year, candidate_local.month, candidate_local.day, 0, 0, 0, tzinfo=tz
            )
            end_of_day_local = start_of_day_local + timedelta(days=1)
            start_utc = start_of_day_local.astimezone(timezone.utc)
            end_utc = end_of_day_local.astimezone(timezone.utc)

            time_filter = or_(
                and_(Reply.scheduled_for >= start_utc, Reply.scheduled_for < end_utc),
                and_(Reply.published_at >= start_utc, Reply.published_at < end_utc),
            )
            day_count = (
                db.query(Reply)
                .join(Reply.review)
                .filter(
                    Reply.tenant_id == tenant.id,
                    Reply.review.has(location_id=location.id),
                    Reply.status.in_([ReplyStatus.SCHEDULED, ReplyStatus.PUBLISHED]),
                    time_filter,
                )
                .count()
            )

            if day_count < daily_cap:
                break

            # Daily cap reached: shift to following day morning
            logger.info(
                "Daily cap reached (%d/%d) for date %s. Shifting to next day morning.",
                day_count,
                daily_cap,
                candidate_local.date(),
            )
            next_day = candidate_local.date() + timedelta(days=1)
            candidate_utc = datetime(
                next_day.year, next_day.month, next_day.day, start_hour, 0, 0, tzinfo=tz
            ).astimezone(timezone.utc) + timedelta(seconds=random.uniform(60, 1800))

        # 5. Check Burst Limit (max N per 10 minutes)
        burst_limit = policy["burst_limit"]
        burst_window_minutes = 10
        max_burst_shifts = 100

        for _ in range(max_burst_shifts):
            window_start = candidate_utc - timedelta(minutes=burst_window_minutes)
            window_end = candidate_utc

            burst_time_filter = or_(
                and_(Reply.scheduled_for >= window_start, Reply.scheduled_for <= window_end),
                and_(Reply.published_at >= window_start, Reply.published_at <= window_end),
            )
            recent_count = (
                db.query(Reply)
                .join(Reply.review)
                .filter(
                    Reply.tenant_id == tenant.id,
                    Reply.review.has(location_id=location.id),
                    Reply.status.in_([ReplyStatus.SCHEDULED, ReplyStatus.PUBLISHED]),
                    burst_time_filter,
                )
                .count()
            )

            if recent_count < burst_limit:
                break

            # Shift forward by burst window
            logger.info(
                "Burst limit reached (%d/%d in %d mins) around %s. Shifting forward by 10 mins.",
                recent_count,
                burst_limit,
                burst_window_minutes,
                candidate_utc,
            )
            candidate_utc += timedelta(minutes=burst_window_minutes)
            # Re-verify active hours after shifting
            candidate_utc = _shift_to_active_hours(candidate_utc)

        return candidate_utc


# Global singleton instance
scheduler_service = SchedulerService()


def get_scheduler_service() -> SchedulerService:
    return scheduler_service
