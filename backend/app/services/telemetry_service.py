import math
from decimal import Decimal
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models.domain import Anomaly, Module, ObservationProfile, TelemetryRecord, TestSession
from app.schemas.dto import TelemetryPacketIn


def calculate_dew_point(temp_c: Decimal | float, humidity_pct: Decimal | float) -> Decimal:
    # Розрахунок точки роси за формулою Магнуса-Тетенса
    t = float(temp_c)
    rh = float(humidity_pct)
    if rh <= 0.0:
        return Decimal(str(round(t - 50.0, 2)))
    a = 17.27
    b = 237.7
    alpha = ((a * t) / (b + t)) + math.log(rh / 100.0)
    dew_point = (b * alpha) / (a - alpha)
    return Decimal(str(round(dew_point, 2)))


async def process_telemetry_batch(
    db: AsyncSession, module: Module, packets: list[TelemetryPacketIn]
) -> tuple[int, int, int, list[Anomaly]]:
    # Пошук єдиної активної сесії для модуля
    session_stmt = select(TestSession).where(
        TestSession.module_id == module.id, TestSession.status == "active"
    )
    active_session = (await db.execute(session_stmt)).scalar_one_or_none()
    if not active_session:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Активну серію випробувань для модуля '{module.serial_number}' не знайдено.",
        )

    # Завантаження паспорта модуля та профілю спостереження
    mod_stmt = (
        select(Module)
        .options(selectinload(Module.passport))
        .where(Module.id == module.id)
    )
    mod_with_passport = (await db.execute(mod_stmt)).scalar_one()
    passport = mod_with_passport.passport
    profile = await db.get(ObservationProfile, active_session.profile_id)
    margin_ratio = (profile.alert_margin_percent / Decimal("100")) if profile else Decimal("0")

    accepted_count = 0
    duplicates_skipped = 0
    detected_anomalies: list[Anomaly] = []

    for pkt in packets:
        # Перевірка на дублікат (packet_id або recorded_at для цього модуля)
        dup_stmt = select(TelemetryRecord.id).where(
            TelemetryRecord.module_id == module.id,
            (TelemetryRecord.packet_id == pkt.packet_id)
            | (TelemetryRecord.recorded_at == pkt.recorded_at),
        )
        if (await db.execute(dup_stmt)).first():
            duplicates_skipped += 1
            continue

        # Перевірка виходу за межі паспорта та буферної зони профілю
        packet_anomalies_data: list[tuple[str, str, Decimal, Decimal, str, str]] = []
        if passport:
            temp_span = passport.max_temp - passport.min_temp
            hum_span = passport.max_humidity - passport.min_humidity
            press_span = passport.max_pressure_hpa - passport.min_pressure_hpa

            checks = [
                ("temperature", "min", pkt.temperature, passport.min_temp, temp_span * margin_ratio, "°C"),
                ("temperature", "max", pkt.temperature, passport.max_temp, temp_span * margin_ratio, "°C"),
                ("humidity", "min", pkt.humidity, passport.min_humidity, hum_span * margin_ratio, "%"),
                ("humidity", "max", pkt.humidity, passport.max_humidity, hum_span * margin_ratio, "%"),
                ("pressure_hpa", "min", pkt.pressure_hpa, passport.min_pressure_hpa, press_span * margin_ratio, " гПа"),
                ("pressure_hpa", "max", pkt.pressure_hpa, passport.max_pressure_hpa, press_span * margin_ratio, " гПа"),
            ]

            for param, l_type, val, limit_val, margin_val, unit in checks:
                if l_type == "min":
                    if val < limit_val:
                        diff = abs(val - limit_val)
                        severity = "critical" if diff > Decimal("5.0") else "warning"
                        desc = f"Порушено мінімальний паспортний поріг '{param}': зафіксовано {val}{unit} (межа: {limit_val}{unit})."
                        packet_anomalies_data.append((param, l_type, val, limit_val, severity, desc))
                    elif margin_val > 0 and val < (limit_val + margin_val):
                        desc = f"Наближення до мінімального порогу '{param}' (зона ризику профілю): {val}{unit} (межа: {limit_val}{unit})."
                        packet_anomalies_data.append((param, l_type, val, limit_val, "warning", desc))
                else:
                    if val > limit_val:
                        diff = abs(val - limit_val)
                        severity = "critical" if diff > Decimal("5.0") else "warning"
                        desc = f"Перевищено максимальний паспортний поріг '{param}': зафіксовано {val}{unit} (межа: {limit_val}{unit})."
                        packet_anomalies_data.append((param, l_type, val, limit_val, severity, desc))
                    elif margin_val > 0 and val > (limit_val - margin_val):
                        desc = f"Наближення до максимального порогу '{param}' (зона ризику профілю): {val}{unit} (межа: {limit_val}{unit})."
                        packet_anomalies_data.append((param, l_type, val, limit_val, "warning", desc))

            # Перевірка ризику випадання конденсату (точка роси)
            dew_point = calculate_dew_point(pkt.temperature, pkt.humidity)
            if (pkt.temperature - dew_point) <= Decimal("2.00") and pkt.humidity >= Decimal("85.00"):
                desc = (
                    f"Ризик конденсації вологи: температура {pkt.temperature}°C наблизилась до "
                    f"точки роси {dew_point}°C при вологості {pkt.humidity}%."
                )
                packet_anomalies_data.append(
                    ("humidity", "max", pkt.humidity, passport.max_humidity, "warning", desc)
                )

        record = TelemetryRecord(
            session_id=active_session.id,
            module_id=module.id,
            packet_id=pkt.packet_id,
            recorded_at=pkt.recorded_at,
            temperature=pkt.temperature,
            humidity=pkt.humidity,
            pressure_hpa=pkt.pressure_hpa,
            is_valid=len(packet_anomalies_data) == 0,
        )
        db.add(record)
        await db.flush()
        accepted_count += 1

        for param, l_type, val, limit_val, severity, desc in packet_anomalies_data:
            anomaly = Anomaly(
                session_id=active_session.id,
                telemetry_id=record.id,
                parameter_name=param,
                limit_type=l_type,
                recorded_value=val,
                passport_limit=limit_val,
                severity=severity,
                description=desc,
            )
            db.add(anomaly)
            detected_anomalies.append(anomaly)

    await db.commit()
    for a in detected_anomalies:
        await db.refresh(a)

    return active_session.id, accepted_count, duplicates_skipped, detected_anomalies