# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""A retry must not start when the shared deadline ends during its delay (fork)."""

from __future__ import annotations

import asyncio
from unittest.mock import MagicMock

import pytest

from skillspector import llm_analyzer_base
from skillspector.llm_analyzer_base import LLMAnalyzerBase, LLMRuntimeLimitError


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(("remaining", "allowed"), [(0.4, False), (0.5, False), (0.6, True)])
def test_deadline_inside_the_delay_stops_the_retry(
    monkeypatch: pytest.MonkeyPatch, asynchronous: bool, remaining: float, allowed: bool
) -> None:
    """The clock never advances here, as with a coarse tick: waking up still shows time left."""
    monkeypatch.setattr(llm_analyzer_base, "get_chat_model", lambda **_kw: MagicMock())
    analyzer = LLMAnalyzerBase(
        base_prompt="test", model="nvidia/openai/gpt-oss-120b", timeout=lambda: remaining
    )
    sleeps: list[float] = []

    async def fake_async_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(llm_analyzer_base.time, "sleep", sleeps.append)
    monkeypatch.setattr(llm_analyzer_base.asyncio, "sleep", fake_async_sleep)

    def wait() -> None:
        if asynchronous:
            asyncio.run(analyzer._asleep_before_retry(0.5))
        else:
            analyzer._sleep_before_retry(0.5)

    if allowed:
        wait()
        assert sleeps == [0.5]
    else:
        with pytest.raises(LLMRuntimeLimitError):
            wait()
        assert sleeps == []
