"""ftlib — which libfreetype rekha's oracles open (rekha 1.2.1). Imported, never run.

In this order:
  1. $REKHA_FREETYPE, a path to a libfreetype.so — and an error when it names nothing, because
     falling through would compare against a library nobody asked for;
  2. the build scripts/ci-build-freetype.sh leaves under build/, the version the oracles are pinned to;
  3. the system's.
The caller decides which VERSION it accepts (scripts/ftshim.py takes 2.14.x only) and prints it.
"""
import ctypes.util
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PINNED = os.path.join(REPO, "build", "freetype-2.14.3", "lib", "libfreetype.so.6")


def path():
    """The library to hand ctypes.CDLL; exits when there is none."""
    asked = os.environ.get("REKHA_FREETYPE")
    if asked:
        if not os.path.isfile(asked):
            sys.exit("ftlib: REKHA_FREETYPE names no file: %s" % asked)
        return asked
    if os.path.isfile(PINNED):
        return PINNED
    found = ctypes.util.find_library("freetype")
    if not found:
        sys.exit("ftlib: no libfreetype here. Run: bash scripts/ci-build-freetype.sh")
    return found
