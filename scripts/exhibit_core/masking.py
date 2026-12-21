"""Keep secrets out of evidence.

SECRETS are formats that are certain, so they're masked, and reported if they're found in evidence. PLACES are where a
password goes, such as PGPASSWORD=: what's there is masked, but never reported, because it may be an example. A team
can add its own patterns, such as customer emails, with `mask:` in exhibit.yml.
"""
import re

MASK = "[masked]"
SECRETS = [
    (re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----.*?(?:-----END (?:[A-Z]+ )*PRIVATE KEY-----|\Z)", re.S), "a private key"),
    (re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "an AWS access key"),
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{50,}\b"), "a GitHub token"),
    (re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}"), "an Anthropic API key"),
    (re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"), "a Slack token"),
    (re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}"), "a GitLab token"),
    (re.compile(r"\b[sr]k_(?:live|test)_[A-Za-z0-9]{16,}\b|\bwhsec_[A-Za-z0-9]{24,}"), "a Stripe key"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{35}(?![0-9A-Za-z_-])|\bGOCSPX-[0-9A-Za-z_-]{20,}"), "a Google key"),
]
VALUE = r"(?:\"[^\"\n]+\"|'[^'\n]+'|[^\s\"';&|]+)"
PLACES = [
    # postgres://user:password@host. The name and the host stay, so the output still makes sense.
    re.compile(r"(\b[a-z][a-z0-9+.-]*://[^\s:/@\"']*:)(?!\[masked\])[^\s/@\"']+(?=@)", re.I),
    # PGPASSWORD=..., $env:PGPASSWORD = "...", MYSQL_PWD=...
    re.compile(r"(\b(?:[A-Z0-9_]*(?:PASSWORD|PASSWD|PASSPHRASE)|MYSQL_PWD|SNOWSQL_PWD)\s?=\s?)(?!\[masked\])" + VALUE),
    re.compile(r"(\bBearer\s+)[A-Za-z0-9._~+/=-]{16,}", re.I),
]


def mask(text, extra=()):
    """Return text with known secrets and the team's own patterns replaced by [masked]."""
    for pattern, _ in SECRETS:
        text = pattern.sub(MASK, text)
    for pattern in PLACES:
        text = pattern.sub(lambda found: found.group(1) + MASK, text)
    for pattern in extra:
        try:
            text = re.sub(pattern, MASK, text)
        except re.error:
            pass  # exhibit.py config reports it
    return text


def find(text):
    """Return what kind of secret the text holds, or None."""
    for pattern, kind in SECRETS:
        if pattern.search(text):
            return kind
    return None


def team_patterns(root):
    """Return the `mask:` patterns from exhibit.yml, or none if it can't be read."""
    from . import config
    try:
        data = config.load(root)
    except config.ConfigError:
        return []
    found = data.get("mask") or []
    return [item for item in found if isinstance(item, str)] if isinstance(found, list) else []
