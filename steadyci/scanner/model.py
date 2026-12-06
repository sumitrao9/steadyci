"""Workflow model: parsed representation of a GitHub Actions workflow file."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class Job:
    name: str
    runs_on: list[str] = field(default_factory=list)
    steps: list["Step"] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)
    if_expr: str | None = None
    needs: list[str] = field(default_factory=list)
    strategy: dict[str, Any] = field(default_factory=dict)
    permissions: dict[str, str] | None = None
    container: Any = None
    services: dict[str, Any] = field(default_factory=dict)


@dataclass
class Step:
    name: str
    uses: str | None = None
    run: str | None = None
    with_: dict[str, Any] = field(default_factory=dict)
    env: dict[str, str] = field(default_factory=dict)
    if_expr: str | None = None


@dataclass
class Workflow:
    path: str
    name: str | None
    on: Any = None
    env: dict[str, str] = field(default_factory=dict)
    permissions: dict[str, str] | None = None
    jobs: list[Job] = field(default_factory=list)
    defaults: dict[str, Any] = field(default_factory=dict)
    concurrency: Any = None

    @property
    def triggers(self) -> list[str]:
        """Return normalized trigger list."""
        if self.on is None:
            return []
        if isinstance(self.on, str):
            return [self.on]
        if isinstance(self.on, list):
            return list(self.on)
        if isinstance(self.on, dict):
            keys = [k for k, v in self.on.items() if v is not False]
            return keys
        return []


def _normalize_runs_on(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(v) for v in value]
    if isinstance(value, dict):
        # matrix include/exclude
        return [str(value.get("group", value))]
    return [str(value)]


def _parse_step(raw: Any) -> Step | None:
    if not isinstance(raw, dict):
        return None
    return Step(
        name=str(raw.get("name", "")),
        uses=raw.get("uses"),
        run=raw.get("run"),
        with_=dict(raw.get("with") or {}),
        env={str(k): str(v) for k, v in (raw.get("env") or {}).items()},
        if_expr=raw.get("if"),
    )


def _parse_job(name: str, raw: Any) -> Job | None:
    if not isinstance(raw, dict):
        return None
    steps = [s for s in (_parse_step(x) for x in raw.get("steps") or []) if s is not None]
    return Job(
        name=name,
        runs_on=_normalize_runs_on(raw.get("runs-on")),
        steps=steps,
        env={str(k): str(v) for k, v in (raw.get("env") or {}).items()},
        if_expr=raw.get("if"),
        needs=list(raw.get("needs") or []),
        strategy=dict(raw.get("strategy") or {}),
        permissions=raw.get("permissions"),
        container=raw.get("container"),
        services=dict(raw.get("services") or {}),
    )


def _build_workflow(raw: Any, path: str) -> Workflow:
    """Build a Workflow from an already-deserialized mapping."""
    if not isinstance(raw, dict):
        return Workflow(path=path, name=None)
    jobs = [
        j
        for j in (_parse_job(str(n), d) for n, d in (raw.get("jobs") or {}).items())
        if j is not None
    ]
    # PyYAML resolves the bare `on:` key to boolean True under YAML 1.1.
    on_val = raw.get("on") if "on" in raw else raw.get(True)
    return Workflow(
        path=path,
        name=raw.get("name"),
        on=on_val,
        env={str(k): str(v) for k, v in (raw.get("env") or {}).items()},
        permissions=raw.get("permissions"),
        jobs=jobs,
        defaults=dict(raw.get("defaults") or {}),
        concurrency=raw.get("concurrency"),
    )


def parse_workflow_file(path: Path) -> Workflow:
    return _build_workflow(yaml.safe_load(path.read_text(encoding="utf-8")), str(path))


def parse_workflow_text(text: str, path: str = "<input>") -> Workflow:
    return _build_workflow(yaml.safe_load(text), path)