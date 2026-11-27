#!/usr/bin/env bash
# Run dbt with credentials taken from a named Snowflake connection (~/.snowflake/connections.toml).
set -euo pipefail
cd "$(dirname "$0")/../dbt"
eval "$(../.venv/bin/python - <<'PY'
import os, tomllib, pathlib
name = os.environ.get("SNOWFLAKE_CONNECTION", "finops")
c = tomllib.loads(pathlib.Path("~/.snowflake/connections.toml").expanduser().read_text())[name]
for k, v in {"SNOWFLAKE_ACCOUNT": c["account"], "SNOWFLAKE_USER": c["user"],
             "SNOWFLAKE_PRIVATE_KEY_PATH": c["private_key_file"], "SNOWFLAKE_ROLE": c["role"]}.items():
    print(f"export {k}='{v}'")
PY
)"
exec ../.venv/bin/dbt "$@" --profiles-dir .
