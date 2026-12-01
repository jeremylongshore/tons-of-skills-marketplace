"""Exercise the published Python init example with an inert SDK fixture."""

import contextlib
import io
import re
import sys
import types
import unittest
from pathlib import Path
from unittest import mock


RECIPE = (
    Path(__file__).resolve().parents[1]
    / "plugins/saas-packs/sentry-pack/skills/sentry-reliability-patterns"
    / "references/graceful-degradation.md"
)


class SentrySafetyRecipeTests(unittest.TestCase):
    def load_recipe(self, init_error=False):
        block = re.search(r"```python\n(.*?)\n```", RECIPE.read_text(), re.S)
        self.assertIsNotNone(block)
        options = {}

        def init(**kwargs):
            if init_error:
                raise RuntimeError("private-init-canary")
            options.update(kwargs)
            options.setdefault("before_send", lambda event, hint: event)

        sdk = types.SimpleNamespace(
            init=init,
            get_client=lambda: types.SimpleNamespace(is_active=lambda: True),
        )
        namespace = {}
        with mock.patch.dict(sys.modules, {"sentry_sdk": sdk}):
            exec(compile(block.group(1), str(RECIPE), "exec"), namespace)
        return namespace, options

    def test_absent_hook_keeps_event(self):
        namespace, options = self.load_recipe()
        self.assertTrue(namespace["init_sentry_safe"]("synthetic-dsn"))
        event = {"message": "synthetic"}
        self.assertIs(options["before_send"](event, {}), event)

    def test_intentional_none_drop_is_preserved(self):
        namespace, options = self.load_recipe()
        namespace["init_sentry_safe"]("synthetic-dsn", before_send=lambda event, hint: None)
        self.assertIsNone(options["before_send"]({"message": "synthetic"}, {}))

    def test_malformed_configured_hook_is_contained(self):
        for hook in (False, 0, ""):
            with self.subTest(hook=hook):
                namespace, options = self.load_recipe()
                namespace["init_sentry_safe"]("synthetic-dsn", before_send=hook)
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    result = options["before_send"]({"message": "private-event-canary"}, {})
                self.assertIsNone(result)
                self.assertNotIn("private-", output.getvalue())

    def test_sanitized_replacement_is_preserved(self):
        namespace, options = self.load_recipe()
        sanitized = {"message": "sanitized"}
        namespace["init_sentry_safe"]("synthetic-dsn", before_send=lambda event, hint: sanitized)
        self.assertIs(options["before_send"]({"message": "private-event-canary"}, {}), sanitized)

    def test_invalid_result_does_not_restore_event(self):
        namespace, options = self.load_recipe()
        namespace["init_sentry_safe"]("synthetic-dsn", before_send=lambda event, hint: False)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertIsNone(options["before_send"]({"message": "private-event-canary"}, {}))
        self.assertNotIn("private-", output.getvalue())

    def test_hook_exception_is_contained_without_payload_logging(self):
        namespace, options = self.load_recipe()

        def failing_hook(event, hint):
            raise RuntimeError("private-hook-canary")

        namespace["init_sentry_safe"]("synthetic-dsn", before_send=failing_hook)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertIsNone(options["before_send"]({"message": "private-event-canary"}, {}))
        self.assertNotIn("private-", output.getvalue())

    def test_init_exception_does_not_echo_sensitive_exception(self):
        namespace, _ = self.load_recipe(init_error=True)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertFalse(namespace["init_sentry_safe"]("synthetic-dsn"))
        self.assertNotIn("private-", output.getvalue())


if __name__ == "__main__":
    unittest.main()
