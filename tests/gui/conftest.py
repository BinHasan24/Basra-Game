"""Fixtures for the GUI tests: pygame runs with dummy video and audio drivers."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pygame
import pytest


@pytest.fixture(scope="session", autouse=True)
def headless_pygame() -> Iterator[None]:
    """Start pygame without a screen or sound card, with a tiny window for ``convert``."""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1, 1))
    yield
    pygame.quit()
