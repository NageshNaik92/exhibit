"""Decide whether a message claims that the work is finished.

A missed claim costs little, but a false alarm annoys people, so anything
unclear is not a claim.
"""
import re

CODE = re.compile(r"```.*?(?:```|\Z)|`[^`\n]*`", re.S)
VERDICT = re.compile(r"^[\s>*_-]*verdict\W+(not done|blocked|done)", re.I | re.M)

CLAIM = re.compile(
    r"""✅ | 🎉
    | \b(?:done|completed|finished|implemented)\b
    | \b(?:is|are|it's|now|fully|work|task)\s+complete\b | ^\W*complete\b(?=\W*$)
    | \bfixed\b(?![-\s]*(?:width|height|size|length|point|rate|cost|price|set|number|position|value))
    | \btests?\s+(?:(?:now|all|also|still|have|are)\s+){0,2}pass(?:es|ed|ing)?\b
    | \b(?:now|it|everything|all|feature|page|fix)\s+works?\b(?!\s+(?:by|like|with|on|in|as\s+follows))
    | \bwork(?:s|ing)\s+(?:now|again|correctly|properly|fine|as\s+(?:expected|intended)|end[\s-]to[\s-]end)\b
    | \b(?:is|are)\s+(?:now\s+)?working\b(?!\s+on\b)
    | \bready\s+(?:to|for)\s+(?:be\s+)?(?:merged?|review(?:ed)?|ship(?:ped)?|use|commit(?:ted)?|deploy(?:ed)?|go)\b
    | \b(?:i|we)(?:['’]ve|\s+have)?\s+(?:now\s+|just\s+|also\s+)?
      (?:added|updated|created|changed|removed|deleted|renamed|refactored|rewrote|rewritten|replaced|built|moved)\b
    """, re.VERBOSE | re.I)

# These turn the claim after them around, if they're close enough: "not yet done", "once the tests pass".
DOUBT = re.compile(
    r"""\b(?:not|never|no|isn['’]t|aren['’]t|wasn['’]t|hasn['’]t|haven['’]t|don['’]t|doesn['’]t|didn['’]t|can['’]?t|cannot
    |couldn['’]t|won['’]t|if|once|when|until|unless|before|after|will|would|should|could|can|may|might|must|to|be|partly|partially
    |almost|nearly|half|what|how|why|whether|get|getting|being|only\s+part)\b""", re.VERBOSE | re.I)
REACH = 5  # words

# The agent is waiting for the user or reporting a problem, whatever else the message says.
WAITING = re.compile(
    r"""\bneed\s+(?:your|you\s+to)\b | \b(?:i['’]m|i\s+am|is|are|am)\s+(?:still\s+)?(?:blocked|stuck)\b
    | \b(?:waiting|wait)\s+(?:for|on)\s+(?:your|you)\b
    | \b(?:not|n['’]t)\s+(?:yet\s+)?(?:done|finished|complete|fixed|ready)\b | \bnot\s+yet\b
    | \bstill\s+(?:fail(?:s|ing)?|broken|running)\b | \btests?\s+(?:(?:still|are|is)\s+){0,2}fail(?:s|ed|ing)?\b
    """, re.VERBOSE | re.I)
OFFER = re.compile(r"\b(?:want\s+me|would\s+you\s+like|do\s+you\s+want|shall\s+i|should\s+i\s+(?:also|commit|push|merge|open|go\s+ahead)|anything\s+else|let\s+me\s+know)\b", re.I)


def is_claim(text):
    """Return True if the message says that the work is finished."""
    if not isinstance(text, str):
        return False
    verdicts = VERDICT.findall(text)
    if verdicts:
        return verdicts[-1].lower() == "done"
    text = CODE.sub(" ", text)
    if WAITING.search(text):
        return False
    sentences = [s.strip() for s in re.split(r"(?<=[.!?:])\s+|\n+", text) if s.strip()]
    # A question at the end means that the agent is waiting, unless it only offers to do more.
    if sentences and sentences[-1].rstrip("*_ ").endswith("?") and not OFFER.search(sentences[-1]):
        return False
    return any(_claims(sentence) for sentence in sentences)


def _claims(sentence):
    if sentence.rstrip("*_ ").endswith("?"):
        return False
    for found in CLAIM.finditer(sentence):
        nearby = " ".join(re.split(r"[,;]", sentence[:found.start()])[-1].split()[-REACH:])
        if not DOUBT.search(nearby):
            return True
    return False
