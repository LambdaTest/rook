import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

END_MONTH = (2026, 11)
SEED = 42


@pytest.fixture(scope="session")
def env(tmp_path_factory):
    """A private DB and incoming dir with generated data and one published pipeline run."""
    base = tmp_path_factory.mktemp("ledger")
    os.environ["DB_PATH"] = str(base / "test.db")
    os.environ["PLANTED_BUGS"] = "off"
    import db
    from pipeline.generate import generate
    from pipeline.run import run_pipeline

    gen = generate(out_dir=base / "incoming", seed=SEED, end_month=END_MONTH)
    db.set_planted_bugs(False)
    result = run_pipeline(incoming=base / "incoming")
    assert result["status"] == "published", result
    return {"base": base, "incoming": base / "incoming", "gen": gen, "run": result}


@pytest.fixture
def bugs(env):
    """Turn planted bugs on for one test, always off again afterwards."""
    import db

    db.set_planted_bugs(True)
    yield
    db.set_planted_bugs(False)
