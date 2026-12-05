"""Make property-based tests reproducible: Hypothesis uses a fixed seed, so the
same examples run on every build (no random pass/fail in Docker)."""
from hypothesis import settings

settings.register_profile("ci", derandomize=True, print_blob=True)
settings.load_profile("ci")
