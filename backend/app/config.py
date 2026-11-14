from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Config(BaseSettings):
    """Values that change from one computer to another, read from backend/.env.

    Not to be confused with the food bank's settings (pickup gap, item limit...),
    which live in the database so the coordinator can change them.
    """

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    database_url: str
    test_database_url: str
    # The key for every keyed hash (HMAC). It lives here, outside the database, so
    # a stolen copy of the database can't be turned back into ID numbers (P2).
    # SecretStr keeps it out of error messages and logs. Back it up (P11).
    secret_key: SecretStr
    # Login cookies are only sent over https. Browsers count localhost as safe,
    # so this stays on while we work. Turn it off only to try the site from a
    # phone on the home network, which uses plain http.
    cookie_secure: bool = True
    # Database connections for each server process, and so how many requests it
    # works on at once (app/door.py). The cloud database must allow this many for
    # every server process, plus a few for the jobs script.
    db_connections: int = 15
    # FastAPI's page that lists every address (/docs). Handy while we work, but on
    # the live site it would show anyone every address, so it's off unless turned on.
    api_docs: bool = False
    # Server errors (500s) are written here, so a crash at 5 pm leaves a record.
    # Never the request's body or query, so never an ID number (P10). Empty: no file.
    error_log: str = str(BACKEND_DIR / "errors.log")

    @field_validator("secret_key")
    @classmethod
    def _long_enough(cls, key: SecretStr) -> SecretStr:
        """A short key like "test" would make every ID hash easy to work back (review X5a, 14 Nov).

        The server then refuses to start, before anyone's number is hashed with it.
        The way to make one is in .env.example: secrets.token_hex(32), 64 characters.
        """
        if len(key.get_secret_value()) < 32:
            raise ValueError(
                "SECRET_KEY must be at least 32 characters. Make one with: "
                'python -c "import secrets; print(secrets.token_hex(32))"'
            )
        return key


config = Config()
