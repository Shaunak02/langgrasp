import os

import pytest

from langgrasp.config import (
    GraspConfig,
    SceneConfig,
    assets_dir,
    load_grasp_config,
    load_scene_config,
)


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Skip tests that need the downloaded models, except in CI, where they must be present."""
    if (assets_dir() / "objects").exists() or os.environ.get("LANGGRASP_REQUIRE_ASSETS") == "1":
        return
    skip = pytest.mark.skip(reason="models missing, run: python assets/download.py")
    for item in items:
        if "needs_assets" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def scene_config() -> SceneConfig:
    return load_scene_config()


@pytest.fixture(scope="session")
def grasp_config() -> GraspConfig:
    return load_grasp_config()
