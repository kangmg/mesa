#!/usr/bin/env python3
"""Bootstrap and preflight helper for MESA runtime environments.

This file is intentionally a thin CLI entry point. Implementation lives in
`mesa_env_support/` for optional bootstrap, scoped runtime checks and installation.
There is no project initialization report or saved runtime-plan lifecycle.
"""

from __future__ import annotations

from mesa_env_support.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
