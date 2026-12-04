"""Compatibility import for the existing modules.mts path."""

import sys

from bots.mts import action_logic

sys.modules[__name__] = action_logic
