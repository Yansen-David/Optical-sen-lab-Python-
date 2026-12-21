"""支持 ``python -m optical_lab``。"""

from __future__ import annotations

import sys

from optical_lab.presentation.cli import main

if __name__ == "__main__":
    sys.exit(main())
