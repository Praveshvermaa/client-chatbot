import asyncio
import sys
from getpass import getpass

from pydantic import ValidationError

from app.auth.exceptions import AuthenticationError
from app.auth.service import get_authentication_service
from app.database.session import engine
from app.schemas.auth import AdminCreate


async def main() -> int:

    print("\nCreate Admin Account")
    print("-" * 30)

    email = input("Email: ").strip()

    full_name = input("Full name: ").strip()

    password = getpass("Password: ")

    confirm_password = getpass(
        "Confirm password: "
    )

    if password != confirm_password:

        print("Passwords do not match.")

        return 1

    try:

        data = AdminCreate(
            email=email,
            full_name=full_name,
            password=password,
        )

        service = get_authentication_service()

        admin = await service.create_admin(data)

        print("\nAdmin created successfully.")
        print(f"Admin ID: {admin.id}")
        print(f"Email: {admin.email}")
        print(f"Full name: {admin.full_name}")

        return 0

    except ValidationError as exc:

        print("\nInvalid account information.")

        for error in exc.errors(
            include_input=False,
            include_context=False,
        ):

            field = ".".join(
                str(item)
                for item in error["loc"]
            )

            print(f"{field}: {error['msg']}")

        return 1

    except AuthenticationError as exc:

        print(f"\nError: {exc}")

        return 1

    finally:

        await engine.dispose()


if __name__ == "__main__":

    if sys.platform == "win32":

        exit_code = asyncio.run(
            main(),
            loop_factory=asyncio.SelectorEventLoop,
        )

    else:

        exit_code = asyncio.run(main())

    raise SystemExit(exit_code)