# Copyright 2026 quasipapa
# SPDX-License-Identifier: Apache-2.0
"""Shared fixtures for the Loewe TV tests."""

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load custom_components/loewe."""
    yield


@pytest.fixture(autouse=True)
def config_dir(hass, tmp_path):
    """A config folder of the test's own, so the image cache (.cache/loewe) starts empty."""
    hass.config.config_dir = str(tmp_path)
    return tmp_path
