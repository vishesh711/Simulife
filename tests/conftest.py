"""Shared fixtures. Tests use a stand-in text encoder, so they need no model download."""

import glob
import os
import random
import zlib

import numpy as np
import pytest

from simulife.agents import base_agent, memory_manager
from simulife.engine.simulation_loop import SimulationEngine

AGENT_CONFIGS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "agent_configs")


class FakeEncoder:
    """Same text, same vector. Carries no meaning, which nothing under test relies on."""

    def __init__(self, *args, **kwargs):
        pass

    def encode(self, texts):
        return np.stack([np.random.default_rng(zlib.crc32(t.encode())).random(384, dtype=np.float32) for t in texts])


@pytest.fixture(autouse=True)
def isolated_run(monkeypatch, tmp_path):
    """Fixed seed, no model download, no language model, and no memories or saves written into the project."""
    monkeypatch.setattr(base_agent, "default_llm_config", lambda: {"provider_type": "mock"})
    monkeypatch.setattr(memory_manager, "SentenceTransformer", FakeEncoder)
    monkeypatch.chdir(tmp_path)
    random.seed(1)


@pytest.fixture
def make_engine():
    def make():
        return SimulationEngine(sorted(glob.glob(os.path.join(AGENT_CONFIGS, "*.json"))))

    return make
