from datetime import datetime, timedelta, timezone
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.domain import (
    Anomaly,
    Module,
    SystemSetting,
    TelemetryRecord,
    TestSession,
    User,
)

DEFAULT_SYSTEM_SETTINGS = [
    ("dew_point_warning_delta", "2.0", "float", "Поріг різниці між температурою та точкою роси (°C)"),
    ("maintenance_wear_threshold", "70.0", "float", "Поріг індексу кліматичного зносу (%) для рекомендації ТО"),
    ("llm_diagnostics_enabled", "true", "bool", "Дозвіл на використання Gemini API для діагностики збоїв"),
    ("max_batch_packets", "500", "int", "Максимальна кількість пакетів у одному запиті телеметрії"),
]


async def ensure_default_settings(db: AsyncSession) -> None:
    for key, val, vtype, desc in DEFAULT_SYSTEM_SETTINGS:
        existing = await db.get(SystemSetting, key)
        if not existing:
            db.add(SystemSetting(key=key, value=val, value_type=vtype, description=desc))
    await db.commit()


async def collect_system_monitoring(db: AsyncSession) -> dict:
    db_status = "healthy"
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_status = "degraded"

    now = datetime.now(timezone.utc)
    day_ago = now - timedelta(hours=24)

    total_users = (await db.execute(select(func.count(User.id)))).scalar_one()
    active_users = (
        await db.execute(select(func.count(User.id)).where(User.is_active.is_(True)))
    ).scalar_one()

    mod_rows = (
        await db.execute(select(Module.status, func.count(Module.id)).group_by(Module.status))
    ).all()
    modules_by_status = {"active": 0, "maintenance": 0, "inactive": 0}
    for st, cnt in mod_rows:
        modules_by_status[st] = cnt

    active_sessions_count = (
        await db.execute(select(func.count(TestSession.id)).where(TestSession.status == "active"))
    ).scalar_one()
    telemetry_records_24h = (
        await db.execute(
            select(func.count(TelemetryRecord.id)).where(TelemetryRecord.received_at >= day_ago)
        )
    ).scalar_one()
    total_anomalies = (await db.execute(select(func.count(Anomaly.id)))).scalar_one()
    critical_anomalies_24h = (
        await db.execute(
            select(func.count(Anomaly.id)).where(
                Anomaly.severity == "critical", Anomaly.detected_at >= day_ago
            )
        )
    ).scalar_one()

    return {
        "database_status": db_status,
        "total_users": total_users,
        "active_users": active_users,
        "modules_by_status": modules_by_status,
        "active_sessions_count": active_sessions_count,
        "telemetry_records_24h": telemetry_records_24h,
        "total_anomalies": total_anomalies,
        "critical_anomalies_24h": critical_anomalies_24h,
        "server_time_utc": now,
    }