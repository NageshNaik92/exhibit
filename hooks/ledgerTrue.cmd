@echo off
rem The same as the "ledger" file, for Windows without Git Bash.
for %%p in (python3 python py) do (
  %%p "%~dp0..\scripts\exhibit.py" ledger && exit /b 0
)
exit /b 0
