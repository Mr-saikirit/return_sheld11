import getpass

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy.exc import IntegrityError

from backend.app.core.security import get_password_hash
from backend.app.database.session import SessionLocal
from backend.app.models.user import User


def main():
    full_name = input("Administrator name: ").strip()
    if len(full_name) < 2:
        raise SystemExit("Administrator name must contain at least 2 characters.")

    try:
        email = TypeAdapter(EmailStr).validate_python(input("Administrator email: ").strip())
    except ValidationError as exc:
        raise SystemExit("Enter a valid administrator email address.") from exc

    password = getpass.getpass("Administrator password (12-72 characters): ")
    if not 12 <= len(password) <= 72:
        raise SystemExit("Administrator password must contain 12-72 characters.")
    if len(password.encode("utf-8")) > 72:
        raise SystemExit("Administrator password must be no more than 72 UTF-8 bytes.")
    if password != getpass.getpass("Confirm administrator password: "):
        raise SystemExit("Passwords do not match.")

    db = SessionLocal()
    try:
        if db.query(User).filter(User.email == email).first():
            raise SystemExit("An account with that email already exists.")

        user = User(
            email=email,
            hashed_password=get_password_hash(password),
            full_name=full_name,
            role="admin",
            is_active=True,
        )
        db.add(user)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise SystemExit("An account with that email already exists.") from exc
    finally:
        db.close()

    print(f"Administrator account created for {email}.")


if __name__ == "__main__":
    main()
