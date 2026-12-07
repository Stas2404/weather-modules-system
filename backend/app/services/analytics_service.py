from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.domain import Module

from app.models.domain import Anomaly, TelemetryRecord, TestSession


async def get_session_metrics(db: AsyncSession, session_id: int) -> dict:
    session = await db.get(TestSession, session_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Серію випробувань з ID={session_id} не знайдено.",
        )

    agg_stmt = select(
        func.count(TelemetryRecord.id).label("cnt"),
        func.min(TelemetryRecord.temperature).label("min_t"),
        func.max(TelemetryRecord.temperature).label("max_t"),
        func.avg(TelemetryRecord.temperature).label("avg_t"),
        func.min(TelemetryRecord.humidity).label("min_h"),
        func.max(TelemetryRecord.humidity).label("max_h"),
        func.avg(TelemetryRecord.humidity).label("avg_h"),
        func.min(TelemetryRecord.pressure_hpa).label("min_p"),
        func.max(TelemetryRecord.pressure_hpa).label("max_p"),
        func.avg(TelemetryRecord.pressure_hpa).label("avg_p"),
    ).where(TelemetryRecord.session_id == session_id)

    row = (await db.execute(agg_stmt)).one()

    anom_stmt = select(func.count(Anomaly.id)).where(Anomaly.session_id == session_id)
    anomalies_count = (await db.execute(anom_stmt)).scalar_one()

    def _r(val):
        return round(float(val), 2) if val is not None else None

    return {
        "id": session.id,
        "title": session.title,
        "status": session.status,
        "records_count": row.cnt,
        "temperature": {"min": _r(row.min_t), "max": _r(row.max_t), "avg": _r(row.avg_t)},
        "humidity": {"min": _r(row.min_h), "max": _r(row.max_h), "avg": _r(row.avg_h)},
        "pressure_hpa": {"min": _r(row.min_p), "max": _r(row.max_p), "avg": _r(row.avg_p)},
        "anomalies_count": anomalies_count,
    }


async def compare_two_sessions(db: AsyncSession, session_a_id: int, session_b_id: int) -> dict:
    a = await get_session_metrics(db, session_a_id)
    b = await get_session_metrics(db, session_b_id)

    def _diff(val_a, val_b):
        if val_a is None or val_b is None:
            return None
        return round(val_b - val_a, 2)

    return {
        "session_a": a,
        "session_b": b,
        "delta": {
            "avg_temp_diff": _diff(a["temperature"]["avg"], b["temperature"]["avg"]),
            "avg_humidity_diff": _diff(a["humidity"]["avg"], b["humidity"]["avg"]),
            "avg_pressure_diff": _diff(a["pressure_hpa"]["avg"], b["pressure_hpa"]["avg"]),
            "anomalies_diff": b["anomalies_count"] - a["anomalies_count"],
        },
    }


async def evaluate_module_maintenance(db: AsyncSession, module_id: int) -> dict:
    module = await db.get(Module, module_id)
    if not module:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Вимірювальний модуль з ID={module_id} не знайдено.",
        )

    sessions_count = (
        await db.execute(select(func.count(TestSession.id)).where(TestSession.module_id == module_id))
    ).scalar_one()
    records_count = (
        await db.execute(select(func.count(TelemetryRecord.id)).where(TelemetryRecord.module_id == module_id))
    ).scalar_one()

    warn_stmt = (
        select(func.count(Anomaly.id))
        .join(TestSession, Anomaly.session_id == TestSession.id)
        .where(TestSession.module_id == module_id, Anomaly.severity == "warning")
    )
    crit_stmt = (
        select(func.count(Anomaly.id))
        .join(TestSession, Anomaly.session_id == TestSession.id)
        .where(TestSession.module_id == module_id, Anomaly.severity == "critical")
    )
    warning_anomalies = (await db.execute(warn_stmt)).scalar_one()
    critical_anomalies = (await db.execute(crit_stmt)).scalar_one()

    # Формула індексу зносу: кожне попередження = 1.5%, критична аномалія = 5.0%, кожні 100 вимірів = 0.5%
    raw_wear = (warning_anomalies * 1.5) + (critical_anomalies * 5.0) + (records_count * 0.005)
    wear_index = min(round(raw_wear, 2), 100.0)
    needs_maintenance = wear_index >= 70.0 or critical_anomalies >= 5

    note = (
        "Рекомендовано позапланове ТО: перевірка герметичності корпусу та калібрування сенсора BME280."
        if needs_maintenance
        else "Стан модуля в межах норми, планове обслуговування за регламентом."
    )

    return {
        "module_id": module.id,
        "serial_number": module.serial_number,
        "total_sessions": sessions_count,
        "total_records": records_count,
        "warning_anomalies": warning_anomalies,
        "critical_anomalies": critical_anomalies,
        "wear_index_percent": wear_index,
        "maintenance_recommended": needs_maintenance,
        "recommendation_note": note,
    }