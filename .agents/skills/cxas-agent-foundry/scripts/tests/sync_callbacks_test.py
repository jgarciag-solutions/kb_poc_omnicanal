# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Tests for sync-callbacks.py relative symlink behavior."""

import importlib.util
import os
import sys
import tempfile
import types
import unittest


def _load_sync_callbacks(tmp_root: str):
    scripts_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    fake_config = types.ModuleType("config")
    fake_config.get_project_path = lambda *parts: os.path.join(tmp_root, *parts)
    fake_config.load_app_name = lambda: "projects/p/locations/l/apps/a"

    prev_config = sys.modules.get("config")
    sys.modules["config"] = fake_config
    try:
        spec = importlib.util.spec_from_file_location(
            "sync_callbacks_mod",
            os.path.join(scripts_dir, "sync-callbacks.py"),
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        if prev_config is None:
            sys.modules.pop("config", None)
        else:
            sys.modules["config"] = prev_config


class SyncCallbacksTest(unittest.TestCase):
    def test_ensure_symlink_creates_relative_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            mod = _load_sync_callbacks(tmp)
            test_src = os.path.join(
                tmp, "evals", "callback_tests", "tests", "root_agent", "before_model_callbacks", "before_model", "test.py"
            )
            symlink_path = os.path.join(
                tmp, "evals", "callback_tests", "agents", "root_agent", "before_model_callbacks", "before_model", "test.py"
            )
            os.makedirs(os.path.dirname(test_src), exist_ok=True)
            os.makedirs(os.path.dirname(symlink_path), exist_ok=True)
            with open(test_src, "w", encoding="utf-8") as f:
                f.write("# test\n")

            found, missing = mod._ensure_symlink(test_src, symlink_path)
            self.assertTrue(found)
            self.assertFalse(missing)
            self.assertTrue(os.path.islink(symlink_path))

            raw_target = os.readlink(symlink_path)
            self.assertFalse(os.path.isabs(raw_target))
            self.assertEqual(
                os.path.normpath(os.path.join(os.path.dirname(symlink_path), raw_target)),
                os.path.normpath(test_src),
            )

    def test_ensure_symlink_replaces_absolute_symlink_with_relative(self):
        with tempfile.TemporaryDirectory() as tmp:
            mod = _load_sync_callbacks(tmp)
            test_src = os.path.join(
                tmp, "evals", "callback_tests", "tests", "root_agent", "after_tool_callbacks", "after_tool", "test.py"
            )
            symlink_path = os.path.join(
                tmp, "evals", "callback_tests", "agents", "root_agent", "after_tool_callbacks", "after_tool", "test.py"
            )
            os.makedirs(os.path.dirname(test_src), exist_ok=True)
            os.makedirs(os.path.dirname(symlink_path), exist_ok=True)
            with open(test_src, "w", encoding="utf-8") as f:
                f.write("# test\n")

            os.symlink(test_src, symlink_path)
            self.assertTrue(os.path.isabs(os.readlink(symlink_path)))

            found, missing = mod._ensure_symlink(test_src, symlink_path)
            self.assertTrue(found)
            self.assertFalse(missing)
            self.assertFalse(os.path.isabs(os.readlink(symlink_path)))
            self.assertTrue(os.path.exists(symlink_path))

    def test_sync_from_local_creates_relative_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            mod = _load_sync_callbacks(tmp)
            app_dir = os.path.join(tmp, "cxas_app", "Demo")
            cb_src = os.path.join(
                app_dir, "agents", "root_agent", "before_model_callbacks", "0", "python_code.py"
            )
            test_src = os.path.join(
                tmp, "evals", "callback_tests", "tests", "root_agent", "before_model_callbacks", "before_model", "test.py"
            )
            os.makedirs(os.path.dirname(cb_src), exist_ok=True)
            os.makedirs(os.path.dirname(test_src), exist_ok=True)
            with open(cb_src, "w", encoding="utf-8") as f:
                f.write("def before_model_callback(*args, **kwargs):\n    return None\n")
            with open(test_src, "w", encoding="utf-8") as f:
                f.write("def test_ok():\n    assert True\n")

            mod.sync_from_local(app_dir)

            symlink_path = os.path.join(
                tmp, "evals", "callback_tests", "agents", "root_agent", "before_model_callbacks", "before_model", "test.py"
            )
            self.assertTrue(os.path.islink(symlink_path))
            self.assertFalse(os.path.isabs(os.readlink(symlink_path)))
            self.assertTrue(os.path.exists(symlink_path))


if __name__ == "__main__":
    unittest.main()
