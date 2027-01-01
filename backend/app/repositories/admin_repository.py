from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.admin import Admin


class AdminRepository:

    async def create_admin(
        self,
        session: AsyncSession,
        *,
        email: str,
        full_name: str,
        password_hash: str,
    ) -> Admin:

        admin = Admin(
            email=email.strip().lower(),
            full_name=full_name.strip(),
            password_hash=password_hash,
            is_active=True,
        )

        session.add(admin)

        await session.flush()

        return admin

    async def get_by_id(
        self,
        session: AsyncSession,
        admin_id: UUID,
    ) -> Admin | None:

        return await session.get(Admin, admin_id)

    async def get_by_email(
        self,
        session: AsyncSession,
        email: str,
    ) -> Admin | None:

        statement = select(Admin).where(
            Admin.email == email.strip().lower()
        )

        return await session.scalar(statement)

    async def update_last_login(
        self,
        session: AsyncSession,
        admin: Admin,
    ) -> Admin:

        admin.last_login_at = datetime.now(timezone.utc)

        await session.flush()

        return admin

    async def update_password(
        self,
        session: AsyncSession,
        admin: Admin,
        password_hash: str,
    ) -> Admin:

        admin.password_hash = password_hash

        await session.flush()

        return admin

    async def update_active_status(
        self,
        session: AsyncSession,
        admin: Admin,
        is_active: bool,
    ) -> Admin:

        admin.is_active = is_active

        await session.flush()

        return admin


admin_repository = AdminRepository()