import sqlite3

import pytest
from pydantic import ValidationError

from proofcv.config import Settings
from proofcv.schemas import Profile
from proofcv.storage import Storage


def test_local_storage_and_config(tmp_path):
    assert Settings(provider="openai").provider_error
    assert Settings(provider="openai", model="fixture", openai_key="fixture",
                    openai_base_url="http://public.example.test/v1").provider_error
    with pytest.raises(ValidationError):
        Profile(name="Invalid\nname")
    store = Storage(tmp_path / "proofcv.sqlite3")
    store.initialize()
    profile = Profile(name="Synthetic Candidate")
    store.save_profile(profile)
    assert store.profile() == profile
    with store.connect(readonly=True) as db:
        assert db.execute("SELECT count(*) FROM search").fetchone()[0] == 0
        with pytest.raises(sqlite3.OperationalError):
            db.execute("DELETE FROM profile")
