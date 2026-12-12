"""Operating-system integration: where files live, what is installed, launcher shortcuts."""

import sys

IS_WINDOWS = sys.platform.startswith("win")
IS_MACOS = sys.platform == "darwin"
IS_LINUX = not (IS_WINDOWS or IS_MACOS)  # and other Unix-likes, which follow the same conventions
