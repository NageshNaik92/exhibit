#!/usr/bin/env python3
"""Exhibit command-line entry point.

Stub: prints the version and exits 0. Subcommands arrive with later features.
"""
import sys

from exhibit_core import __version__


def main():
    print("exhibit " + __version__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
