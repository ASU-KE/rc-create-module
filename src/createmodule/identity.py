"""Work out who is creating the module (for the BLAME line)."""

from __future__ import annotations

import getpass
import os
import pwd


class IdentityError(Exception):
    pass


def parse_gecos(gecos: str, fallback: str) -> str:
    """Extract a full name from a GECOS field.

    Handles the ASU form '[ First Last - University Staff - ... ]' and the
    classic 'First Last,room,phone,...' form. Returns fallback if empty.
    """
    text = gecos.strip().removeprefix("[").removesuffix("]")
    text = text.split(",")[0].split(" - ")[0]
    return " ".join(text.split()) or fallback


def login_name() -> str:
    try:
        return os.getlogin()
    except OSError:
        return getpass.getuser()


def full_name(username: str) -> str:
    try:
        entry = pwd.getpwnam(username)
    except KeyError as e:
        raise IdentityError(f"user '{username}' not found") from e
    return parse_gecos(entry.pw_gecos, username)
