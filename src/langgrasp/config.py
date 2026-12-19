"""Typed configuration loaded from YAML files."""

import os
from pathlib import Path
from typing import Any, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

DEFAULT_CONFIG_DIR = Path("configs")


def assets_dir() -> Path:
    return Path(os.environ.get("LANGGRASP_ASSETS", "assets"))


class _Config(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ObjectConfig(_Config):
    name: str
    category: str
    description: str
    indirect: tuple[str, ...] = Field(min_length=1)
    model: str
    scale: float = Field(gt=0)
    mass: float = Field(gt=0)


class CameraConfig(_Config):
    position: tuple[float, float, float]
    look_at: tuple[float, float, float]
    fovy_deg: float = Field(gt=0, lt=180)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    depth_noise: float = Field(ge=0)


class SceneConfig(_Config):
    objects: tuple[ObjectConfig, ...]
    min_objects: int = Field(ge=1)
    max_objects: int
    workspace_x: tuple[float, float]
    workspace_y: tuple[float, float]
    min_gap: float = Field(ge=0)
    settle_time: float = Field(gt=0)
    camera: CameraConfig

    @model_validator(mode="after")
    def _check(self) -> Self:
        categories = {obj.category for obj in self.objects}
        if not self.min_objects <= self.max_objects <= len(categories):
            raise ValueError("need min_objects <= max_objects <= number of object categories")
        if len({obj.name for obj in self.objects}) != len(self.objects):
            raise ValueError("object names must be unique")
        return self


class GraspConfig(_Config):
    finger_depths: tuple[float, ...] = Field(min_length=1)
    table_clearance: float = Field(ge=0)
    max_width: float = Field(gt=0, le=0.08)
    yaw_steps: int = Field(ge=1)
    pregrasp_height: float = Field(gt=0)
    lift_height: float = Field(gt=0)
    success_height: float = Field(gt=0)
    hold_time: float = Field(gt=0)

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.success_height >= self.lift_height:
            raise ValueError("success_height must be below lift_height")
        return self


class ModelConfig(_Config):
    """A model on Hugging Face, pinned to a commit."""

    model: str
    revision: str


class DetectorConfig(ModelConfig):
    type: Literal["owlv2", "grounding_dino"]
    threshold: float = Field(ge=0, le=1)


class PerceptionConfig(_Config):
    detector: DetectorConfig
    segmenter: ModelConfig


def _read_yaml(path: Path) -> Any:
    with path.open(encoding="utf-8") as file:
        return yaml.safe_load(file)


def load_scene_config(path: Path = DEFAULT_CONFIG_DIR / "scene.yaml") -> SceneConfig:
    raw = _read_yaml(path)
    raw["objects"] = _read_yaml(path.parent / raw.pop("objects_file"))
    return TypeAdapter(SceneConfig).validate_python(raw)


def load_grasp_config(path: Path = DEFAULT_CONFIG_DIR / "grasp.yaml") -> GraspConfig:
    return GraspConfig.model_validate(_read_yaml(path))


def load_perception_config(
    path: Path = DEFAULT_CONFIG_DIR / "perception.yaml",
) -> PerceptionConfig:
    return PerceptionConfig.model_validate(_read_yaml(path))


def load_language_config(path: Path = DEFAULT_CONFIG_DIR / "language.yaml") -> ModelConfig:
    return ModelConfig.model_validate(_read_yaml(path))
