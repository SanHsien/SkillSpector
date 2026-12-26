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

"""SanHsien fork plugin: report tests the product cannot run on this platform as skipped.

Since 2.12.0 the product writes report files only where ``O_NOFOLLOW`` and ``dir_fd``
are available, and refuses ``--output`` elsewhere (Windows) with one fixed message.
Upstream's CLI tests assume POSIX and write reports to files, so on Windows they fail
with that refusal instead of exercising what they test.

Tests about something the platform does not have at all (POSIX execute bits, process
groups, extensionless PATH stubs) are listed in ``_UNSUPPORTED`` and skipped by
capability.

For file output, this plugin turns exactly those refusals into skips, and only when the capability
probe says secure file output is missing. Any other failure, or this message on a
platform that does support secure output, is left as a failure. Loaded by
``tools/dev_check.ps1`` with ``-p tests.fork_platform_skips``; upstream files are not
modified.
"""

from __future__ import annotations

import gc
import os
import time

import pytest

from tests.platform_support import (
    BACKSLASH_IS_FILENAME_CHAR,
    COARSE_MONOTONIC_CLOCK,
    EXEC_BITS_ENFORCED,
    HAS_KILLPG,
    SECURE_FILE_OUTPUT,
    SECURE_FILE_OUTPUT_REFUSAL,
    SHEBANG_CLI_STUBS_SUPPORTED,
    SKIP_COARSE_MONOTONIC_CLOCK,
    SKIP_NO_EXEC_BITS,
    SKIP_NO_KILLPG,
    SKIP_NO_SECURE_FILE_OUTPUT,
    SKIP_NO_SHEBANG_CLI,
    SKIP_NO_SYMLINK,
    SYMLINKS_SUPPORTED,
)

# Windows caps one environment variable at 32,767 characters. Some upstream tests
# are parametrized with whole payloads, so ``PYTEST_CURRENT_TEST`` (node id + stage)
# overflows and pytest errors before the test runs. The variable is informational
# only; cap it so those tests run here.
_ENV_VALUE_LIMIT = 32_000
_SKIP_NO_BACKSLASH_NAME = "Windows cannot create a file whose name contains a backslash"
_ERROR_PRIVILEGE_NOT_HELD = 1314  # Windows: symlink creation without the privilege

_WINDOWS_NAMES = "this platform strips a trailing space and forbids < and > in file names"
_LEXICAL_PARENT = "this platform resolves '..' lexically, before following a symlink"


def _always(params: dict) -> bool:
    return True


# Upstream tests whose subject does not exist on this platform: (missing capability,
# test path and name, which parameters are affected, reason). Listed here so the
# upstream files stay unmodified; every other parameter still runs.
_UNSUPPORTED = (
    (
        not SHEBANG_CLI_STUBS_SUPPORTED,
        "unit/test_check_release_approval.py::",
        _always,
        SKIP_NO_SHEBANG_CLI,
    ),
    (
        not SHEBANG_CLI_STUBS_SUPPORTED,
        "unit/test_download_release_distributions.py::",
        _always,
        SKIP_NO_SHEBANG_CLI,
    ),
    (
        not SHEBANG_CLI_STUBS_SUPPORTED,
        "unit/test_create_github_release.py::test_rejects_unqualified_release_before_mutating_github",
        lambda params: "missing-peer" in params.values(),
        SKIP_NO_SHEBANG_CLI,
    ),
    (
        not HAS_KILLPG,
        "unit/test_check_release_regressions.py::test_probe_runs_outside_checkout_and_captures_timeout",
        _always,
        SKIP_NO_KILLPG,
    ),
    (
        not EXEC_BITS_ENFORCED,
        "nodes/test_nested_artifacts.py::test_visible_python_zipapp_is_inspected_without_concealment",
        lambda params: params["interpreter"] is None and params["executable"],
        SKIP_NO_EXEC_BITS,
    ),
    (
        not EXEC_BITS_ENFORCED,
        "nodes/test_nested_artifacts.py::test_executable_zip_without_zipapp_header_or_suffix_stays_flagged",
        _always,
        SKIP_NO_EXEC_BITS,
    ),
    (
        not EXEC_BITS_ENFORCED,
        "nodes/test_passive_documentation_images.py::"
        "test_native_graph_keeps_image_coverage_separate_from_reference_findings",
        lambda params: params["role"] == "executable",
        SKIP_NO_EXEC_BITS,
    ),
    (
        not BACKSLASH_IS_FILENAME_CHAR,
        "nodes/test_input_origin.py::test_real_materialization_retains_origin_and_cleanup",
        _always,
        _WINDOWS_NAMES,
    ),
    (
        not BACKSLASH_IS_FILENAME_CHAR,
        "tests/test_reference_destinations.py::"
        "test_markdown_destinations_preserve_present_and_missing_targets",
        lambda params: "<" in params["target"] and not params["present"],
        _WINDOWS_NAMES,
    ),
    (
        not BACKSLASH_IS_FILENAME_CHAR,
        "tests/test_reference_destinations.py::"
        "test_escaped_angle_filename_does_not_resolve_different_file",
        _always,
        _WINDOWS_NAMES,
    ),
    (
        not BACKSLASH_IS_FILENAME_CHAR,
        "unit/test_cli.py::test_validate_report_destination_keeps_original_symlink_parent_check",
        _always,
        _LEXICAL_PARENT,
    ),
    (
        os.name == "nt",  # os.replace cannot swap a file another handle holds open.
        "unit/test_osv_local_db.py::test_index_reuse_and_archive_replacement",
        _always,
        "this platform cannot replace a snapshot while a scan still has it open",
    ),
    (
        COARSE_MONOTONIC_CLOCK,
        "unit/test_static_runner_prepared_context.py::test_preparation_obeys_artifact_runtime_limit",
        _always,
        SKIP_COARSE_MONOTONIC_CLOCK,
    ),
    (
        COARSE_MONOTONIC_CLOCK,
        "analyzers/test_static_patterns.py::"
        "test_static_regex_engine_interrupts_unterminated_prefixes",
        _always,
        SKIP_COARSE_MONOTONIC_CLOCK,
    ),
)

_REFUSED_KEY = pytest.StashKey[bool]()


def _install_recorder(item: pytest.Item) -> list[tuple[object, str, object]]:
    """Wrap every loaded reference to the product's refusal check for this test."""
    import sys

    from skillspector import file_output

    original = file_output.require_secure_file_output

    def recording() -> None:
        try:
            original()
        except ValueError:
            item.stash[_REFUSED_KEY] = True
            raise

    patched: list[tuple[object, str, object]] = []
    for module in list(sys.modules.values()):
        if getattr(module, "require_secure_file_output", None) is original:
            patched.append((module, "require_secure_file_output", original))
            module.require_secure_file_output = recording
    return patched


def _platform_skip_reason(
    item: pytest.Item, report: pytest.TestReport, call: pytest.CallInfo[None]
) -> str | None:
    if not report.failed:
        return None
    text = " ".join(str(report.longrepr).split())
    if not SECURE_FILE_OUTPUT:
        # Subprocess-based tests cannot be observed in-process; fall back to the
        # product's exact refusal text in the failure report.
        if item.stash.get(_REFUSED_KEY, False) or SECURE_FILE_OUTPUT_REFUSAL in text:
            return SKIP_NO_SECURE_FILE_OUTPUT
    excinfo = call.excinfo
    if (
        not SYMLINKS_SUPPORTED
        and excinfo is not None
        and isinstance(excinfo.value, OSError)
        and getattr(excinfo.value, "winerror", None) == _ERROR_PRIVILEGE_NOT_HELD
        and any(
            entry.name == "symlink_to" or entry.name == "symlink" for entry in excinfo.traceback
        )
    ):
        return SKIP_NO_SYMLINK
    if (
        os.name == "nt"
        and excinfo is not None
        and isinstance(excinfo.value, ValueError)
        and str(excinfo.value).startswith("Invalid name ")
        and "\\" in str(excinfo.value)
        and excinfo.traceback[-1].name == "with_name"
    ):
        return _SKIP_NO_BACKSLASH_NAME
    return None


def pytest_configure(config: pytest.Config) -> None:
    from _pytest import runner

    original = runner._update_current_test_var

    def capped(item: pytest.Item, when) -> None:
        if when and len(item.nodeid) + 16 > _ENV_VALUE_LIMIT:
            os.environ["PYTEST_CURRENT_TEST"] = f"{item.nodeid[:_ENV_VALUE_LIMIT]}... ({when})"
            return
        original(item, when)

    runner._update_current_test_var = capped


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    active = [row for row in _UNSUPPORTED if row[0]]
    for item in items:
        for _missing, target, affects, reason in active:
            if target not in item.nodeid:
                continue
            callspec = getattr(item, "callspec", None)
            if affects(callspec.params if callspec else {}):
                item.add_marker(pytest.mark.skip(reason=reason))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item: pytest.Item, nextitem: pytest.Item | None):
    patched = [] if SECURE_FILE_OUTPUT else _install_recorder(item)
    try:
        yield
    finally:
        for module, name, value in patched:
            setattr(module, name, value)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[None]):
    outcome = yield
    report: pytest.TestReport = outcome.get_result()
    reason = _platform_skip_reason(item, report, call) if report.when in {"setup", "call"} else None
    if reason is not None:
        report.outcome = "skipped"
        report.longrepr = (str(item.path), item.location[1] or 0, f"Skipped: {reason}")


_longest_collection = 0.0


def pytest_runtest_logfinish(nodeid: str, location: tuple) -> None:
    """Keep one garbage collection from spending a rule's whole CPU allowance.

    Thousands of finished tests leave millions of live objects behind. A full collection
    then takes longer than the scanner's 0.25 s per-rule allowance, and the rule that
    happens to be running reports ``runtime_limit``. A real scan has a small heap.
    """
    global _longest_collection
    if gc.get_count()[2] < 5 and len(gc.get_objects(generation=2)) < 200_000:
        return
    started = time.thread_time()
    gc.collect()
    _longest_collection = max(_longest_collection, time.thread_time() - started)
    gc.freeze()


def pytest_terminal_summary(terminalreporter) -> None:
    terminalreporter.write_line(
        f"fork_platform_skips: {gc.get_freeze_count()} objects frozen, "
        f"longest collection between tests {_longest_collection:.3f} s"
    )
