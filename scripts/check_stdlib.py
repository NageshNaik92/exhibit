#!/usr/bin/env python3
"""Fail if anything in scripts/ imports a module outside the standard library.

    python scripts/check_stdlib.py
"""
import ast
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent

# Python 3.8 and 3.9 don't have sys.stdlib_module_names.
STDLIB_38 = frozenset("""
    __future__ _thread abc aifc antigravity argparse array ast asynchat asyncio asyncore atexit
    audioop base64 bdb binascii binhex bisect builtins bz2 cProfile calendar cgi cgitb chunk
    cmath cmd code codecs codeop collections colorsys compileall concurrent configparser
    contextlib contextvars copy copyreg crypt csv ctypes curses dataclasses datetime dbm decimal
    difflib dis distutils doctest email encodings ensurepip enum errno faulthandler fcntl
    filecmp fileinput fnmatch formatter fractions ftplib functools gc genericpath getopt getpass
    gettext glob grp gzip hashlib heapq hmac html http idlelib imaplib imghdr imp importlib
    inspect io ipaddress itertools json keyword lib2to3 linecache locale logging lzma mailbox
    mailcap marshal math mimetypes mmap modulefinder msilib msvcrt multiprocessing netrc nis
    nntplib nt ntpath nturl2path numbers opcode operator optparse os ossaudiodev parser pathlib
    pdb pickle pickletools pipes pkgutil platform plistlib poplib posix posixpath pprint profile
    pstats pty pwd py_compile pyclbr pydoc pydoc_data pyexpat queue quopri random re readline
    reprlib resource rlcompleter runpy sched secrets select selectors shelve shlex shutil signal
    site smtpd smtplib sndhdr socket socketserver spwd sqlite3 sre_compile sre_constants
    sre_parse ssl stat statistics string stringprep struct subprocess sunau symbol symtable sys
    sysconfig syslog tabnanny tarfile telnetlib tempfile termios textwrap this threading time
    timeit tkinter token tokenize trace traceback tracemalloc tty turtle turtledemo types typing
    unicodedata unittest urllib uu uuid venv warnings wave weakref webbrowser winreg winsound
    wsgiref xdrlib xml xmlrpc zipapp zipfile zipimport zlib
""".split())


def outside_imports(folder):
    """Return (file, line, module) for each import that isn't standard or local."""
    standard = getattr(sys, "stdlib_module_names", STDLIB_38)
    local = {p.stem for p in folder.glob("*.py")}
    local |= {p.name for p in folder.iterdir() if (p / "__init__.py").is_file()}
    found = []
    for path in sorted(folder.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), str(path))):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                modules = [node.module]
            else:
                continue
            for module in modules:
                if module.split(".")[0] not in standard | local:
                    found.append((path.relative_to(folder).as_posix(), node.lineno, module))
    return found


def main():
    found = outside_imports(SCRIPTS)
    for name, line, module in found:
        print("scripts/%s:%d imports %s, which isn't in the standard library" % (name, line, module))
    if not found:
        print("scripts/ uses only the standard library.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
