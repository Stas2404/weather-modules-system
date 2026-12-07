from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_admin, log_audit
from app.db.session import get_db
from app.models.domain import AuditLog, SystemSetting, User
from app.schemas.dto import (
    AuditLogOut,
    ModuleWearEstimateOut,
    SystemMonitoringOut,
    SystemSettingOut,
    SystemSettingUpdate,
    UserOut,
    UserUpdate,
)
from app.services.admin_service import collect_system_monitoring, ensure_default_settings
from app.services.analytics_service import evaluate_module_maintenance

router = APIRouter(prefix="/admin", tags=["Administration"])


@router.get("/monitoring", response_model=SystemMonitoringOut)
async def get_monitoring_dashboard(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    # Моніторинг стану БД, користувачів, IoT-модулів та аномалій
    return await collect_system_monitoring(db)


@router.get("/settings", response_model=list[SystemSettingOut])
async def get_system_settings(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    # Перегляд усіх системних параметрів конфігурації
    await ensure_default_settings(db)
    result = await db.execute(select(SystemSetting).order_by(SystemSetting.key))
    return result.scalars().all()


@router.put("/settings/{key}", response_model=SystemSettingOut)
async def update_system_setting(
    key: str,
    payload: SystemSettingUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    # Зміна системного параметра з фіксацією в журналі аудиту
    await ensure_default_settings(db)
    setting = await db.get(SystemSetting, key)
    if not setting:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Системний параметр '{key}' не знайдено.",
        )

    old_value = setting.value
    setting.value = payload.value
    if payload.description is not None:
        setting.description = payload.description

    await db.commit()
    await db.refresh(setting)

    await log_audit(
        db,
        action="UPDATE_SYSTEM_SETTING",
        success=True,
        user_id=admin.id,
        entity_type="SystemSetting",
        entity_id=key,
        ip_address=request.client.host if request.client else None,
        details={"old_value": old_value, "new_value": payload.value},
    )
    return setting


@router.get("/users", response_model=list[UserOut])
async def list_all_users(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    # Список усіх користувачів системи
    result = await db.execute(select(User).order_by(User.id))
    return result.scalars().all()


@router.patch("/users/{user_id}", response_model=UserOut)
async def admin_update_user(
    user_id: int,
    payload: UserUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    # Управління ролями (admin/researcher) та статусом активності користувача
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Користувача не знайдено.")

    if user.id == admin.id:
        if payload.role is not None and payload.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Неможливо зняти права адміністратора із власного облікового запису.",
            )
        if payload.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Неможливо заблокувати власний обліковий запис.",
            )

    changes = {}
    if payload.role is not None and payload.role != user.role:
        changes["role"] = {"old": user.role, "new": payload.role}
        user.role = payload.role
    if payload.is_active is not None and payload.is_active != user.is_active:
        changes["is_active"] = {"old": user.is_active, "new": payload.is_active}
        user.is_active = payload.is_active

    await db.commit()
    await db.refresh(user)

    if changes:
        await log_audit(
            db,
            action="ADMIN_UPDATE_USER",
            success=True,
            user_id=admin.id,
            entity_type="User",
            entity_id=str(user.id),
            ip_address=request.client.host if request.client else None,
            details=changes,
        )
    return user


@router.get("/audit-logs", response_model=list[AuditLogOut])
async def read_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    action: str | None = None,
    success: bool | None = None,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """Перегляд журналу аудиту подій та адміністративних дій."""
    stmt = select(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if success is not None:
        stmt = stmt.where(AuditLog.success == success)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/modules/{module_id}/maintenance-forecast", response_model=ModuleWearEstimateOut)
async def get_module_maintenance_forecast(
    module_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    # Оцінка кліматичного зносу модуля та необхідності превентивного ТО
    return await evaluate_module_maintenance(db, module_id)