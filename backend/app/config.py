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
    # How long the list of pickup times is kept before the database is read again
    # (review H6, 14 Nov). 0 reads it every time, as the tests do.
    pickup_days_kept_seconds: float = 1.0
    # What each jobs run did, numbers only (app/jobs.py). A new file at 1 MB, the
    # last 5 kept (review 21.10, 15 Nov). Empty: no file, the screen only.
    jobs_log: str = str(BACKEND_DIR / "jobs.log")
    # Password checks at once in each server process (review H5, 14 Nov). Each uses
    # 64 MB and a whole processor core for a moment: about the number of cores.
    password_checks_at_once: int = 2
    # FastAPI's page that lists every address (/docs). Handy while we work, but on
    # the live site it would show anyone every address, so it's off unless turned on.
    api_docs: bool = False
    # Server errors (500s) are written here, so a crash at 5 pm leaves a record.
    # Never the request's body or query, so never an ID number (P10). Empty: no file.
    error_log: str = str(BACKEND_DIR / "errors.log")
    # Where the pretend Link2Feed keeps its made-up people (app/link2feed.py), until the
    # food bank has a real API key. Never committed. The demo uses a file of its own.
    pretend_link2feed_file: str = str(BACKEND_DIR / "pretend_link2feed.json")
    # Where the pretend email service puts what it "sends" (app/mail.py), until there's a
    # real one. It stands for the students' own inboxes. Never committed.
    pretend_inbox_file: str = str(BACKEND_DIR / "pretend_inbox.json")
    # The website's own address, for the links in emails. Set, never taken from the
    # request: a request saying it came for another website would otherwise get a
    # password link pointing there (password-reset poisoning). Here: the Vite dev server.
    site_url: str = "http://localhost:5173"
    # app.dev_accounts makes accounts with easy passwords (Admin123...). It only runs
    # where this is turned on, in .env on our own laptop. Its "this computer only"
    # check isn't enough: on the live server the database is on the same computer too.
    dev_accounts: bool = False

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
