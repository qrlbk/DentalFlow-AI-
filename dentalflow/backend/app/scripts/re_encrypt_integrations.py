"""
Utility to re-encrypt integration secrets with current key.

Usage:
  python -m app.scripts.re_encrypt_integrations
"""

import asyncio

from sqlalchemy import select

from app.core.config import settings
from app.core.crypto import decrypt_secret, encrypt_secret
from app.core.database import async_session_factory
from app.models.integration import Integration


def _rotate_config(cfg: dict) -> dict:
    out = dict(cfg or {})
    for key in ("access_token_encrypted", "bot_token_encrypted", "secret_token_encrypted"):
        val = out.get(key)
        if isinstance(val, str) and val:
            plaintext = decrypt_secret(val)
            out[key] = encrypt_secret(plaintext)
    out["encryption_version"] = "v1"
    out["key_id"] = settings.integration_crypto_key_id
    return out


async def run() -> None:
    async with async_session_factory() as db:
        rows = (await db.execute(select(Integration))).scalars().all()
        changed = 0
        for r in rows:
            cfg = dict(r.config or {})
            if cfg.get("key_id") == settings.integration_crypto_key_id and cfg.get("encryption_version") == "v1":
                continue
            r.config = _rotate_config(cfg)
            r.encryption_version = "v1"
            r.key_id = settings.integration_crypto_key_id
            changed += 1
        await db.commit()
        print(f"Re-encrypted integrations: {changed}")


if __name__ == "__main__":
    asyncio.run(run())

