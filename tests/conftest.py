"""Set default environment variables so the tests can run on a classic Linux \
        box."""

import os

os.environ.setdefault("INDICO_TEST_USE_DOCKER", "unix:///var/run/docker.sock")
os.environ.setdefault("INDICO_TEST_REDIS_CACHE_URL", "redis://localhost/0")
