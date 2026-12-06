"""Shared test setup."""

import os

# Tests never trace to LangSmith, even with the developer's .env loaded: the demo project keeps
# only real conversations. Set before api/app.py runs load_dotenv, which does not override it.
os.environ["LANGSMITH_TRACING"] = "false"
