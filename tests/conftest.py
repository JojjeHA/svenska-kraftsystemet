
"""Shared fixtures for Svenska kraftsystemet tests."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[1]

INTEGRATION_PATH = (
    PROJECT_ROOT
    / "custom_components"
    / "svenska_kraftsystemet"
)


@pytest.fixture
def load_module(monkeypatch):
    """Load standalone integration modules without starting Home Assistant."""

    package_name = "_svenska_kraftsystemet_test"

    package = ModuleType(package_name)
    package.__path__ = [str(INTEGRATION_PATH)]
    package.__package__ = package_name

    monkeypatch.setitem(sys.modules, package_name, package)

    def _load(module_name: str):
        """Load a module from the integration source directory."""

        qualified_name = f"{package_name}.{module_name}"

        if qualified_name in sys.modules:
            return sys.modules[qualified_name]

        module_path = INTEGRATION_PATH / f"{module_name}.py"

        spec = importlib.util.spec_from_file_location(
            qualified_name,
            module_path,
        )

        if spec is None or spec.loader is None:
            raise ImportError(
                f"Unable to load module: {module_name}"
            )

        module = importlib.util.module_from_spec(spec)

        monkeypatch.setitem(
            sys.modules,
            qualified_name,
            module,
        )

        spec.loader.exec_module(module)

        return module

    yield _load

    # Remove modules imported indirectly through relative imports.
    for name in tuple(sys.modules):
        if name.startswith(f"{package_name}."):
            sys.modules.pop(name, None)
