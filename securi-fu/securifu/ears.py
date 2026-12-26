"""How a teacher understands what somebody writes, without a model at work.

For everything that can be meant there are a few sentences that people say: for each answer to a question of a
lesson, for each question that a teacher can answer, and for the small things of a talk, such as "again,
please". What somebody writes is compared with all of them, in two ways:

- by words. Words with the same meaning count as one, rare words count more than common ones, "not" turns a word
  around, and small typing mistakes are forgiven.
- by meaning. words.bin holds a short vector for each of 18,000 English words. The mean of the words of a sentence
  points to what the sentence is about. studio/words.py says how the file is made.

The best sentence wins when it is good enough and clearly better than the next. Otherwise the teacher asks back.
"""

import functools
import json
import math
import pathlib
import re
import unicodedata
import zlib
from collections import Counter

FILE = pathlib.Path(__file__).with_name("words.bin")

# Several words that are one thing. The longer ones come first.
PHRASES = [(re.compile(rf"\b(?:{old})\b"), f" {new} ") for old, new in (
    (r"(what|who|where|when|why|how|that|there|here)'?s", r"\1 is"), (r"(it|he|she)'s", r"\1 is"), (r"let's", "let us"), (r"i'?m", "i am"), (r"(i|you|we|they)'?ve", r"\1 have"), (r"you'?re", "you are"), (r"(we|they)'re", r"\1 are"),
    (r"(i|you|we|they|he|she|it|that)'(?:ll|d)", r"\1 will"), (r"'s", ""),
    (r"can ?not|can'?t", "can not"), (r"won'?t", "will not"), (r"(do|does|did|is|are|was|were|would|should|could|has|have|had|must|need|ai)n'?t", r"\1 not"),
    (r"password (?:managers?|safes?|apps?|vaults?|keepers?)|keepass(?:xc)?|bitwarden|1password|lastpass", "vault"),  # One thing, and no manager who wants a password.
    (r"service ?desk|help ?desk|it[- ](?:support|department|team|people|guys?|desk)|(?:security|support|it) team|tech support|the it", "servicedesk"),
    (r"(?:turn|turned|turning) (?:it |them |that )?down|(?:say|said|press|tap|hit|click|choose|answer) (?:on )?no|not (?:approv(?:e|ing)|accept(?:ing)?|allow(?:ing)?|authori[sz](?:e|ing)|permit(?:ting)?)|not (?:press|tap|hit|click|say) (?:on )?(?:yes|ok|okay)|no to(?= (?:it|all|every|both|each|them|that|the)\b)", "refuse"),
    (r"(?:say|said|press|tap|hit|click|choose|answer) (?:on )?(?:yes|ok|okay)", "approve"),
    (r"(?:sign|signed|signing|log|logged|logging)[- ]?(?:in|on|into)|login|logon|signin", "signin"), (r"(?:sign|signed|signing|log|logged|logging)[- ]?(?:out|off)|logout", "signout"),
    (r"(?:two|2|multi|second)[- ]?(?:factor|step|fa)s?(?: authentication| verification)?|mfa|2fa|authenticator(?: app)?", "secondfactor"),
    (r"(?:mobile|cell|smart) phones?|(?:my|your|his|her|their|our|lost|stolen|work|company) phones?(?! (?:calls?|numbers?|lines?)\b)|(?:i|smart|cell)phones?|handsets?|mobiles?", "mobile"),  # The thing in a pocket, and not a call.
    (r"e-?mails?", "mail"), (r"text messages?|sms", "text"), (r"pull requests?|merge requests?|prs?", "pullrequest"),
    (r"(?:(?:do|does|did|will|would) )?not (\w+) anything", r"\1 nothing"), (r"right away|straight away|at once|immediately|asap|as soon as possible|instantly", "now"), (r"(?:call|ring|phone)(?:ing)? (?:them |him |her |you |me |it )?back|callback", "callback"),
    (r"(?:chat ?gpt|copilot|gemini|claude|chat ?bots?|llms?|language models?|ai (?:assistants?|tools?|chat|models?))", "assistant"), (r"artificial intelligence", "ai"),
    (r"(?:on|by|with) my own|by myself|myself|my own|your own|own", "own"), (r"co-?workers?|team ?mates?", "colleague"), (r"made[- ]up|make(?:s)? (?:things |stuff |it )?up|making (?:things |stuff |it )?up", "invent"),
    (r"look(?:s|ed|ing)? (?:at|into|up)|take a look", "check"), (r"set ?up", "setup"), (r"roll(?:ed|ing)? ?back|go back to", "rollback"), (r"least privileges?", "leastprivilege"),
)]
GROUPS = """
refuse decline reject refuse deny dismiss
approve approve accept allow authorise authorize permit
report report tell told inform notify alert flag escalate raise
call call phone ring dial telephone
fake fake false bogus fraud fraudulent scam phoney phony spoof spoofed forged counterfeit
real real genuine authentic legit legitimate trustworthy
check check verify confirm validate inspect examine review compare
hold hold wait pause delay postpone suspend
stop stop halt block prevent
boss boss manager supervisor chief director superior
colleague colleague workmate
computer computer laptop pc desktop notebook workstation
delete delete remove erase wipe purge
pay pay payment transfer remit wire
customer customer client
send send forward share pass
give give hand provide
fix fix repair correct
limit limit restrict cap throttle constrain narrow
permission permission right privilege scope
secret secret credential
revoke revoke withdraw cancel invalidate disable deactivate kill
rotate rotate renew replace
test test try
record record log entry trail journal
open open view
write write type enter
wrong wrong incorrect mistaken
quick quick fast urgent hurry rush
now now first
danger danger dangerous risky risk unsafe harmful
safe safe secure
copy copy paste
document document file attachment
website website site page webpage
link link url
password password pw pwd passphrase passwd
code code otp
question question query
assistant assistant bot
ignore ignore disregard overlook
start start begin
end end finish expire
new new fresh
old old previous earlier former
person person human
buy buy purchase order
build build compile
deploy deploy release ship publish launch
change change modify edit alter update amend
undo undo revert rollback restore
company company organisation organization firm business employer
proof proof evidence
owner owner responsible accountable
steal steal stole stolen theft thief thieves robbed nicked pinched swiped snatched burgled
lose lose lost loss missing mislaid misplaced
break break broke broken crash crashed
strange strange odd weird suspicious unusual fishy dodgy
money money cash funds
child child children kid kids son daughter
"""
OPPOSITE = {"approve": "refuse", "refuse": "approve", "real": "fake", "fake": "real", "safe": "danger", "danger": "safe"}
NOT = {"not", "no", "never", "without", "nor", "neither"}
EMPTY = set("a an the this that these those it its i me my we us our you your he she they him his her them their one some any all of to in on at by for from with as and or but so if then than there here is are "
            "was were be been being am do does did doing done have has had having can could would should will shall may might must need just really please also too very much more most only even still yet "
            "about into out up down over again what which who whom whose how when where why because get got getting let lets make makes want wants like know think say says said see something somebody someone anything "
            "thing things way ways use using used kind sort lot bit going go goes come comes put take takes well okay ok yes hi hello hey thanks thank".split())
CONCEPT = {}
MAP = 0.55  # How much the meaning counts, next to the words.
VOTES = (1, 0.6, 0.5, 0.5, 0.4, 0.4, 0.3, 0.3)  # How much each of the best sentences of a teacher counts when somebody looks for one.
NAMED = 0.2  # What the name of a subject adds in the middle of a longer sentence: "a Flask app for the planning team".


def _stem(word):
    """The word in a common form: "requests", "requested" and "requesting" look the same."""
    if len(word) <= 3 or word.isdigit():
        return word
    word = re.sub(r"(?<=[a-z]{3})i[sz](?=e|ing|ation|er)", "iz", word)
    for end, least, new in (("ations", 4, "at"), ("ation", 4, "at"), ("ments", 4, ""), ("ment", 4, ""), ("ies", 2, "y"), ("ied", 2, "y"), ("sses", 2, "ss"), ("ings", 3, ""), ("ing", 3, ""), ("ers", 4, ""), ("er", 4, ""),
                            ("ely", 3, ""), ("ly", 4, ""), ("ed", 3, ""), ("es", 3, ""), ("s", 3, ""), ("e", 3, "")):
        if word.endswith(end) and len(word) - len(end) >= least and not (end == "s" and word.endswith(("ss", "us", "is"))):
            word = word[:-len(end)] + new
            break
    if len(word) > 3 and word[-1] == word[-2] and word[-1] not in "aeiouls":
        word = word[:-1]
    return re.sub(r"(?<=[a-z]{2})(?:e|at)$", "", word) if len(word) > 4 else word


for _line in GROUPS.strip().splitlines():
    _name, *_words = _line.split()
    CONCEPT.update({_stem(word): _name for word in _words})
CONCEPT.update({name: name for name in ("servicedesk", "secondfactor", "pullrequest", "callback", "signin", "signout", "own", "invent", "rollback", "leastprivilege")})


@functools.lru_cache(20_000)
def _plain(text):
    """The text in small letters, with everything that is one thing as one word."""
    text = " ".join(text.lower().replace("’", "'").replace("‘", "'").replace("c#", "csharp").split())[:1500]
    for pattern, new in PHRASES:
        text = " ".join(pattern.sub(new, text).split())  # One space between two words, or the next pattern misses "not approve" in "don't approve".
    return text


def words(text):
    return re.findall(r"[a-z0-9]+", _plain(text))


@functools.lru_cache(20_000)
def signs(text):
    """What a sentence is about, in order: stems and names for groups of words. A word after "not" is its opposite, or carries a mark."""
    out, turned = [], 0
    for word in re.findall(r"[a-z0-9]+|[.,;:?]", _plain(text)):
        if word in ".,;:?":
            turned = 0
        elif word in NOT:
            turned = 3  # It counts for the next word that says something, if that comes soon.
        elif word in EMPTY and word not in CONCEPT:
            turned = max(0, turned - 1) if word in ("to", "the", "a", "any", "it", "be") else turned
        else:
            sign = CONCEPT.get(_stem(word), _stem(word))
            out.append(OPPOSITE.get(sign, "~" + sign) if turned else sign)
            turned = 0
    return tuple(out)


# ---- the meaning of words

@functools.cache
def _map():
    """The words and their vectors. The file begins with one line about itself and one line with all words."""
    about, names, raw = zlib.decompress(FILE.read_bytes()).split(b"\n", 2)
    size = json.loads(about)["size"]
    return {word: place * size for place, word in enumerate(names.decode().split(" "))}, memoryview(raw).cast("b"), size


ENGLISH = set("the and to of with for you my we what how that this not have it is a i are can do if".split())
# Names from the work with computers that our list of words does not hold. Whoever writes "bcrypt or scrypt?" speaks no foreign language.
TERMS = set("aes ansible apis asan asvs aspnet bcrypt bitbucket blazor ciphertext cloudtrail cobol codeql cors cosign csharp csp csrf delphi dependabot deserialisation deserialization devops devsecops django dmz dotnet dpia drupal dsar ecc "
            "ecdsa edr eslint express fastapi firmware flask fortran gcm gcp gemfile gitlab golang goroutine goroutines gradle grype hibernate hmi hsm hsts httponly ics infosec jenkins joomla jpa jupyter jwt jwts kem keychain keystore kms kotlin "
            "kubectl laravel libfuzzer linq llm llms magento mainframe masvs maven mfa microservice microservices modbus monorepo mutex nextjs nodejs nonces nuget numpy obfuscation ot pandas pentest pentesting php plc plcs podman polyfill "
            "pytorch rce redux regex regexes renovate repos rsa rtu rubygems rustc samesite saml scada scrypt sdk secops semgrep sentinel serialization siem sigstore soar splunk sso svelte swiftui symfony toml trivy typescript unwrap valgrind vite "
            "vpn vue webauthn webpack webview wordpress xcode xdr xss xxe zizmor".split())


def foreign(text):
    """Whether somebody writes in another language: with other letters, or with three words or more of which at least half are none that we know."""
    letters = [sign for sign in text if sign.isalpha()]
    if 1 < sum(ord(sign) > 0x24F for sign in letters) >= 0.5 * len(letters):  # Beyond the Latin letters.
        return True
    found = [word for word in words("".join(sign for sign in unicodedata.normalize("NFKD", text) if not unicodedata.combining(sign))) if not word.isdigit()]
    strange = sum(word not in _map()[0] and word not in TERMS and word.isalpha() for word in found if len(word) > 1)  # "argon2" and "log4j" are names in every language.
    return len(found) > 2 and (strange >= 0.6 * len(found) or strange >= 0.5 * len(found) and not ENGLISH & set(found))


@functools.lru_cache(20_000)
def meaning(text):
    """Where a sentence points to, as a vector of length 1. None when no word of it is known."""
    known, raw, size = _map()
    rows = [raw[known[word]:known[word] + size] for word in words(text) if word in known]
    if not rows:
        return None
    total = [float(sum(column)) for column in zip(*rows)]
    length = math.sqrt(sum(value * value for value in total)) or 1.0
    return [value / length for value in total]


_dot = getattr(math, "sumprod", None) or (lambda a, b: sum(x * y for x, y in zip(a, b)))


def _near(a, b):
    """Whether one word is the other one with a small typing mistake."""
    if abs(len(a) - len(b)) > 1 or a[0] != b[0] and a[1:2] != b[1:2]:
        return False
    if len(a) == len(b):
        wrong = [n for n in range(len(a)) if a[n] != b[n]]
        return len(wrong) == 1 or len(wrong) == 2 and wrong[1] == wrong[0] + 1 and a[wrong[0]] == b[wrong[1]] and a[wrong[1]] == b[wrong[0]]
    short, long = sorted((a, b), key=len)
    return any(long[:n] + long[n + 1:] == short for n in range(len(long)))


class Bank:
    """Sentences, and what each of them means."""

    def __init__(self, entries):
        """`entries` are pairs of a meaning and a sentence."""
        entries = list(entries)
        self.lines = [(what, signs(text)) for what, text in entries]
        self.points = [meaning(text) for _, text in entries]
        self.exact = {" ".join(words(text)): what for what, text in entries}
        count = Counter(sign for _, found in self.lines for sign in set(found))
        self.weight = {sign: math.log(1 + len(self.lines) / number) for sign, number in count.items()}
        self.most = max(self.weight.values(), default=1.0)
        self.vectors, self.where = [], {}
        for place, (_, found) in enumerate(self.lines):
            vector = self._vector(found)
            self.vectors.append(vector)
            for sign in vector:
                self.where.setdefault(sign, []).append(place)

    def _vector(self, found):
        out = Counter()
        for sign in found:
            out[sign] = max(out[sign], self.weight.get(sign, self.most))
        for pair in zip(found, found[1:]):  # Two words side by side say a little more than both alone.
            if pair[0] in self.weight and pair[1] in self.weight:
                out[pair] = 0.35 * (self.weight[pair[0]] + self.weight[pair[1]])
        size = math.sqrt(sum(value * value for value in out.values())) or 1
        return {sign: value / size for sign, value in out.items()}

    def spell(self, found):
        """The same signs, with small typing mistakes put right."""
        out = []
        for sign in found:
            if sign not in self.weight and len(sign.lstrip("~")) > 3 and sign.lstrip("~") not in _map()[0]:
                close = [known for known in self.weight if len(known) > 3 and (known[0] == "~") == (sign[0] == "~") and _near(sign, known)]
                sign = min(close, key=lambda known: (self.weight[known], known)) if close else sign
            out.append(sign)
        return tuple(out)

    def marks(self, text, by_words=1 - MAP, by_meaning=MAP):
        """How well a text fits each meaning, from 0 to 1: its best sentence. The highest comes first."""
        vector, sums, point = self._vector(self.spell(signs(text))), Counter(), meaning(text)
        if not vector:  # "Who are you?" has no word that says something alone. Its meaning has to be enough.
            by_words, by_meaning = 0, by_words + by_meaning
        else:  # A word that nobody knows says nothing. "What does zorbing mean?" is not close to every other "what does it mean".
            telling = [word for word in words(text) if word not in EMPTY]
            strange = sum(word not in _map()[0] and self.spell((CONCEPT.get(_stem(word), _stem(word)),))[0] not in self.weight for word in telling)
            by_meaning *= 1 - 0.8 * strange / (len(telling) or 1)
        for sign, value in vector.items():
            for place in self.where.get(sign, ()):
                sums[place] += value * self.vectors[place][sign]
        best = {}
        for place, (what, _) in enumerate(self.lines):
            mark = by_words * sums[place] + (by_meaning * max(0.0, _dot(point, self.points[place])) if point and self.points[place] else 0)
            if mark > best.get(what, 0):
                best[what] = mark
        if (same := " ".join(words(text))) in self.exact:
            best[self.exact[same]] = 1.0
        return sorted(best.items(), key=lambda item: (-item[1], str(item[0])))


SAYS_NO = re.compile(r"\b(?:not(?! (?:sure|only|just|simply)\b)|never|no(?! (?:problem|problems|matter|worries|doubt)\b)|nor|neither|nobody|nothing|none)\b")
NEVER = re.compile(r"\s*(?:(?:no|well|and|but|so|then|i|we|you|they|would|will|should|must|do|does|can|may|probably|definitely|certainly|just|absolutely) )*(?:not(?! (?:sure|only|just|simply|know|think|believe|see|understand|care|mind|want|like|have|need|remember)\b)|never)\b")  # A sentence that begins with a no: "I would never", "do not".
PARTS = re.compile(r"\s*[,;.]\s*|\s+\b(?:but|instead|rather|so)\b\s+", re.I)
WIDE = set("ask call phone ring tell send use give keep look check go get let show leave set".split())  # What somebody does with these depends on the rest of the sentence.
RULED_OUT = re.compile(r"(?:^|[,;.]|\b(?:and|but)\b)\s*(?:not|never)\s+(?!only|just|simply)(?:the|a|an|my|our|his|her|their|this|that|those|by|with|from|on|in|to|at|for)\b[^,;.]*?(?=[,;.]|\b(?:and|but)\b|$)", re.I)


def denies(text):
    """Whether a sentence says "not" in some way. "Not approve" is one word here, "refuse", and does not count."""
    return bool(SAYS_NO.search(_plain(text)))


def agreed(text):
    """The parts of a message without a "not". "Never the link, I open my bookmark" leaves "I open my bookmark"."""
    return ", ".join(part for part in PARTS.split(text) if part.strip() and not denies(part))


def denied(text):
    """The parts of a message that say "not"."""
    return [part for part in PARTS.split(text) if part.strip() and denies(part)]


def against(text, lines):
    """Whether "not" stands between a message and the closest of these sentences. "I would never use the link" does not mean "Use the link"."""
    near = Bank(enumerate(lines)).marks(text)
    if not near:
        return False
    mine, theirs = set(signs(text)), {sign for line in lines for sign in signs(line)}
    close, said = _plain(lines[near[0][0]]), _plain(text)
    if NEVER.match(said) or len(PARTS.split(text)) == 1 and re.search(r"\b(?:i|we) (?:would |will )?(?:not|never)\b", said) and not re.search(r"\bso\b", said):
        return not NEVER.match(close) and not any(sign[0] == "~" and sign in theirs for sign in mine)
    if denies(text):  # "The short way, users will not notice." Here the "not" gives a reason. It has to hit a word of the option.
        return any(sign[0] == "~" and sign not in theirs and sign[1:] in theirs for sign in mine)
    return bool(SAYS_NO.search(close)) and any("~" + sign in theirs and sign not in theirs for sign in mine)


def enough(text, lines):
    """Whether a message says enough to stand for an option. One word does only when a sentence of the option begins with it: "report it" is "Report it now" and not "the coverage report"."""
    mine = list(dict.fromkeys(signs(text)))
    if len(mine) != 1:
        return len(mine) > 1
    begins = lambda line: next((CONCEPT.get(_stem(word), _stem(word)) for word in words(line)), None)  # noqa: E731
    return not WIDE & set(words(text)) and any(begins(line) == mine[0] for line in lines)


def choice(text, options, said):
    """Which of a few options somebody means. `said` holds sentences for each option. Returns pairs of a place and a mark, the best first."""
    if len(words(rest := RULED_OUT.sub(" ", text))) > 2:  # "Not the finder, somebody who may decide." What somebody rules out does not help an option.
        text = rest
    bank = Bank([(place, line) for place, option in enumerate(options) for line in (option, *(said[place] if place < len(said) else ()))])
    mine = dict.fromkeys(bank.spell(signs(text)))
    bags = [{sign for what, found in bank.lines if what == place for sign in found} for place in range(len(options))]
    share = {sign: sum(sign in bag for bag in bags) for bag in bags for sign in bag}  # A word that stands in all options helps with none.
    total = sum(1 / share[sign] if sign in share else 0.6 for sign in mine)
    lines, points = dict(bank.marks(text, 1, 0)), dict(bank.marks(text, 0, 1))
    out = []
    for place, bag in enumerate(bags):
        covered = sum(1 / share[sign] for sign in mine if sign in bag) / total if total else 0
        out.append((place, (1 - MAP) * (0.55 * lines.get(place, 0) + 0.45 * covered) + MAP * points.get(place, 0)))
    return sorted(out, key=lambda item: (-item[1], item[0]))


# ---- a decision about a live request

FINE = re.compile(r"\b(?:nothing|not|no|without|never)(?: \w+){0,3} (?:wrong|odd|strange|suspicious|suspect|against|problems?|doubts?|concerns?|objections?|issues?|complaints?|bad|unusual|worry|worries|danger|(?:reason|need) to (?:hold|stop|refuse|wait|block|ask))\b(?: (?:it|this|that|them))?|\b(?:all|everything|the rest|the others|two|both) (?:is|are|looks?|seems?) (?:fine|ok|okay|good)\b(?= (?:but|except))|\bnothing (?:stops|prevents|speaks against|keeps) (?:me|us|it|this|that)\b")
ODD = re.compile(r"\b(?:odd|strange|weird|suspicious|suspect|fishy|dodgy|(?:looks?|seems?|feels?|sounds?) funny|wrong|mistake|off|bad|false|fake|forged|smells?|stinks?|contradicts?|contradiction|differs?|different|differently|mismatch|disagrees?|against|doubts?|doubtful|problems?|danger|dangerous|risky|unsafe|flags?|except|apart from"
                 r"|not (?:(?:be|so|quite|really|very|too|all|even|look|looking|seem) )*(?:right|ok|okay|good|fine|correct|true|real|safe|normal|clean|consistent|approved|match|matches|matching|fit|fits|agree|agrees|add up|trust|like|believe|the same|in order))\b")
GONE = re.compile(r"\b(?:missing|unreadable|empty|blank|unavailable|locked|broken|gone|error|closed to me|(?:does|do|did|will|would|can|could|is|are) not (?:there|open|opened|load|loading|loaded|available|work|working|readable|show|showing|come up|see|read|access|find)|can not (?:be )?(?:opened|read|loaded|seen|found)|no (?:record|text|access|content)|nothing (?:in it|there|comes up|shows))\b")
LOOKS = re.compile(r"(?: (?:at|into|it|them|those|these|first|again|closer|that|this|now|please|around|a|quickly|myself|then|before i decide))*")
OPENS = re.compile(r"(?:(?:yes|but|no|wait|please|can|could|may|i|we|would|will|want|need|like|to|let|me|us|you|just|first|then|ok|okay|and|have|a|now) )*(?:open|show|see|read|view|look at|look into|look|check|give me|inspect|study|check out)\b")
REFUSES = re.compile(r"(?:^|[,;.:]\s*|\b(?:so|then|therefore|hence) )(?:no|nope|nah|never(?! mind)|stop|hold|halt|reject|refuse|decline|deny|cancel|veto)\b(?! (?:idea|clue|matter|worries))|\b(?:refuse|reject|decline|deny|hold it|hold this|hold that|stop it|stop this|stop that|(?:send|give|hand) (?:it|this|that|them|him|her) (?:back|away)|(?:of course|absolutely|certainly|definitely|probably|better|rather|let us|lets) not|not going to|stop here|do not buy|over my dead body|i pass|stays? here|freeze|back to (?:the )?sender|on hold|block|cancel|halt|veto|say no|no way|no go|switch(?:ed)? (?:it |this |that )?off|turn (?:it |this |that )?off"
                     r"|(?:do|would|will|should|must|can|could) not (?:do|let|go|pay|sign|send|release|proceed|agree|give|grant|start|merge|install|ship|close|reopen|use|keep|put|reset|show|retry|change|say yes|want)|not (?:ready|now|like this|yet))\b")
UNSURE = re.compile(r"\b(?:not (?:so |quite |really |very |too |at all )?(?:sure|certain|convinced|clear)|unsure|yeah,? right$|maybe|perhaps|probably|possibly|i guess|i suppose|(?:i|we) hope|hopefully|hard to say|decides?|(?:you|he|she|they) think|your call|up to you|whatever you|if you say)\b")
LETS = re.compile(r"\b(?:not|never) (?:refuse|reject|decline|deny|hold|stop|block|cancel|halt|object)\b")
ASKS_FIRST = re.compile(r"\b(?:ask|callback|call|ring|phone|find out|check with|speak to|talk to|need (?:to know )?more|more (?:information|info|details|facts)|clarify|enquire|inquire)\b")
AGREES = re.compile(r"(?:^|[,;.:]\s*|\b(?:so|then|ok|okay|yes|and|let us|lets) )(?:yes|yep|yeah|yup|sure|go|approved)\b|\b(?:approve|accept|agree|agreed|proceed|go ahead|go on|go for it|do it|let it|let them|let him|let her|good to go|green light)\b|\b(?:good|ok|okay|fine) (?:by|with|for) me\b|\bworks for (?:me|us)\b|\b(?:by all means|absolutely|of course|certainly|definitely|make it so|(?:have|got) my (?:ok|okay|approval|blessing|yes)|(?:is|was) a yes)\b|^(?:confirmed|cleared)$|\b(?:permission|access|request) granted\b|\b(?:am|are) (?:fine|ok|okay|happy) with (?:it|this|that|them)\b|\b(?:it|they|he|she|this|that) (?:can|may) (?:go|go out|go through|pass)\b"
                    r"|^(?:ok|okay|yes|yep|yeah|sure|fine),? (?:then |and |just )?(?:pay|send|release|ship|merge|install|start|close|allow|let|give|grant|reset|retry|change|put|use|show|keep|block|reopen|deliver|do)\b")
LOOKS_FINE = re.compile(r"\b(?:all good|all fine|all clear|looks? (?:good|right|ok|okay|fine|correct|clean|normal)|(?:is|are|seems?) (?:good|ok|okay|fine|correct|right|in order|clean|true|normal)|agrees|match|matches|fits?|adds? up|consistent|in order|checks? out)\b")
LATER = (r"(?:if|unless|until|till|provided|providing|assuming|as (?:soon|long) as|on (?:one |the |a )?condition|in case|subject to|pending|depend(?:s|ing)?|once(?! (?:more|again)\b)|when(?:ever)?"
         r"|after(?! (?:all|reading|checking|opening|looking|seeing|having)\b)|before|later|afterwards|soon|tonight|tomorrow|(?:on )?(?:mon|tues|wednes|thurs|fri|satur|sun)day|next (?:week|month|time)|the day after|not (?:yet|before|until))\b")
YES_WORDS = re.compile(r"\b(?:yes|yep|yeah|yup|ok|okay|sure|fine|good(?: to go)?|go ahead|go on|go for it|go|approve|approved|accept|accepted|agree|agreed|proceed|do it|let (?:it|them|him|her)(?: (?:in|go|through|pass|be))?|granted)\b(?: (?:it|this|that|them|him|her))?")
AWAITS = re.compile(rf"\W*(?:(?:but|and|only|just|please|then|now|again)\b\W*)*(?:{LATER}|half\b|part\b|partly\b|in (?:principle|theory)\b|as far as\b|minus\b|apart from\b|(?:the|only) (?:first|second|third|last)\b|by (?:the|my|our|his|her) )")  # What comes right after the yes: "yes, if", "approve it later", "approve half of it".
BORROWED = re.compile(rf"(?:^|[,;.:]\s*|\b(?:and|but|then|so) )(?:only )?(?:{LATER}|wait\b)|\b(?:could|might|almost|nearly|about to|(?:was|were) going to|tempt(?:ed|ing)|in theory|in principle|normally|usually|like to|supposed to|expected to|(?:everyone|everybody|someone|somebody) else"
                      r"|(?:he|she|they|you|somebody|someone|everybody|everyone|(?:the|my|our|his|her) (?:boss|manager|director|ceo|caller|sender|supplier|customer|client|colleague|team|agent|user)) (?:wants?|wanted|needs?|expects?|asks?|asked|told|tells?|says?|said|claims?|insists?|urges?|thinks?|would)|(?:it|that|they) says?|give (?:me|us)|take (?:back|it)|withdraw|(?:i|we) (?:would |will |do )?need|not just|(?:i|we|you|they|nobody) can(?:not| not)|(?:has|have|needs?) to|(?:mad|crazy|wrong|stupid) to)\b|^first\b")  # What stands before the yes: a condition, a wish, or the yes of somebody else.
INSIDE = re.compile(r"\b(?:let|leave|keep) (?:it|them|him|her|this|that|the \w+) (?:in|be|alone|open|through|pass|go|stay|work|carry on|continue|keep|as|signed|logged)\b|\b(?:he|she|they|it) (?:may|can|is allowed to|are allowed to) (?:stay|go on|go|continue|work|pass|keep|do)\b|\b(?:allow|permit) (?:it|him|her|them|this)\b|\bgive (?:him|her|them) access\b|\blet (?:it|them|him|her) (?:in|go)\b")
MEANS_YES = re.compile(r"^(?:yes|yep|yeah|ok|okay|sure|fine|good|go)\b")
NUMBER = {"first": 0, "1st": 0, "1": 0, "one": 0, "second": 1, "2nd": 1, "2": 1, "two": 1, "middle": 1, "third": 2, "3rd": 2, "3": 2, "three": 2, "last": -1}
COUNTED = re.compile(r"\b(?:the|record|records|number|and|no) (first|second|third|last|middle|1st|2nd|3rd|[123]|one|two|three)\b(?: (?:one|record|paper|file))?|\b(?:open|read|show|see) (second|third|last|middle|1st|2nd|3rd|[123]|two|three)\b|\b(first|second|third|last|middle) (?:one|record|paper|file)\b|^(1|2|3|first|second|third|last)$")
ORDERS = set("approve accept allow hold stop ask refuse reject release close send start install merge ship use show keep give grant reset retry change put block deliver reopen open let check run provided providing assuming condition unless until once later wait after before half part only normally usually".split())  # "Approve" is an order, and "the approvals" are a record.
EVERY = re.compile(r"\b(?:all|every|everything|each|them|(?:the )?records|the rest)\b")


def named(said, labels):
    """The records that a sentence names, by their label or by their number, and what is left of the sentence without them."""
    found, rest = [], f" {said} "
    for place in sorted(range(len(labels)), key=lambda place: -len(labels[place])):
        if (line := " ".join(words(labels[place]))) and f" {line} " in f" {' '.join(re.findall('[a-z0-9]+', rest))} ":
            found.append(place)
            rest = re.sub(r"\W+".join(map(re.escape, line.split())), " it ", rest)
    if not found:
        bags = [set(words(label)) - EMPTY for label in labels]
        said = {word for word in words(rest)} - ORDERS - EMPTY - NOT
        marks = sorted(((sum(any(_stem(word) == _stem(other) for other in said) for word in bag) / (len(bag) or 1), place) for place, bag in enumerate(bags)), reverse=True)
        if marks[0][0] >= 0.5 and marks[0][0] > marks[1][0]:
            found.append(marks[0][1])
            rest = " ".join("it" if word in said and any(_stem(word) == _stem(other) for other in bags[marks[0][1]]) else word for word in re.findall(r"[a-z0-9]+|[^\sa-z0-9]", rest))
    if not found:
        for match in COUNTED.finditer(rest.strip()):
            place = NUMBER[next(group for group in match.groups() if group)]
            found.append(place if place >= 0 else len(labels) - 1)
        rest = COUNTED.sub(" it ", rest) if found else rest
    return sorted({place for place in found if place < len(labels)}), " ".join(rest.split())


PLAIN = set("""yes yep yeah yup ok okay sure fine right good great well alright please go ahead on do it the a is are be all both each three two one of them they these those records record and so then i we us him her he she this that lets
    everything looks look seems seem in order clear clean approve approved approval agree agreed accept accepted permission access request granted confirm confirmed cleared have has seen see read opened checked check checks out from my your side works work for me you just now
    happy with green light give gives proceed matches match fits fit adds up say says would will can may absolutely certainly definitely course means by am thing make made after reading checking opening looking having signed sign done ready here let go through pass thanks thank to sounds sound back up use using keep send""".split())  # The words of a plain yes. The words of the request and of its records come on top.
ORDER = re.compile(r"\b(?:go ahead|go on|go for it|do it|proceed|approved?|accept(?:ed)?|i agree|agreed|let (?:it|them|him|her))\b")  # These words name a go-ahead. "Ok", "good" and "fine" also begin a thought: "ok, this looks like a trick".
TODAY = re.compile(r"\b(?:go ahead|do it|proceed|approve|accept|i agree)\b")  # The visitor decides now. "She approved it" is what somebody else did.
OTHERS = re.compile(r"\b(?:he|she|they)\b(?: \w+){0,3} (?:yes|approved?|accept(?:ed)?|agreed?|granted|happy|confirmed|signed|cleared|permission|(?:ok|okay|fine|good) with)\b")
ONLY_READ = re.compile(r"\b(?:opened|read|seen|looked)\b(?!.*\b(?:fits?|match(?:es)?|fine|good|clear|clean|order|right|adds? up|back it|go ahead|do it|approve|proceed|no|nothing)\b)")  # "Yes, I have opened all of them" decides nothing yet.
PART = re.compile(r"\b(?:one|two|first|second|third|these|those|this one|that one)\b")  # "Two of them are fine" speaks of a part and decides nothing.
WHOLE = re.compile(r"\b(?:all|everything|each|every|three|both)\b")
STEERS = re.compile(r"(?:please |now |then |just )*(?:go (?:back|on|through)|say|then i)\b")  # "Go back" and "go on" steer the talk.
NAMED_FIRST = re.compile(r"(?:(?:yes|ok|okay|sure|then|so|please|just|i|we|would)\W+)*(?:go ahead|do it|proceed|(?:approve|accept)(?: (?:it|this|that))?) ?[,;:.]")
I_SEE = re.compile(r"\W*(?:well|right|good|great)\W*")
WONDERS = re.compile(r"(?:so i (?:just )?go\b|(?:so |and )?(?:is|are|am|do(?! (?:it|not)\b)|does|did|was|were|has|shall|should|(?:can|may|will|would|have|had) (?:i|we|you|he|she|it|they))\b)")  # A question without its mark.
DENIES = re.compile(r"\b(?:not|no|never|nobody|none|nothing|neither|nor|cannot|without)\b")


def plain_yes(text, act, labels):
    """Whether every word belongs to a plain yes. A list of everything that people say instead of a yes would never be complete, and a list of what they say for a yes is short."""
    said = _plain(text)
    if WONDERS.match(said) or STEERS.match(said) or ONLY_READ.search(said) or PART.search(said) and not WHOLE.search(said) and not TODAY.search(said) or OTHERS.search(said) and not TODAY.search(OTHERS.sub(" ", said)):
        return False
    said = LETS.sub(" ", FINE.sub(" ", said))
    return not DENIES.search(said) and set(words(said)) <= PLAIN | set(words(act)) | {word for label in labels for word in words(label)}


def decision(text, act, labels):
    """What somebody decides about a request, in the few words that people use for it. Returns go, reason, sure, hold, ask, open, yes, if or nothing, and the places of the records that they name.

    A go-ahead is judged at once. So "go" is a plain yes, "reason" a yes that says why, and "sure" anything that sounds like a yes and needs a question first. "Yes, if the supplier confirms" is an "if"."""
    move, places, rest = _decide(text, act, labels)
    if move in ("go", "yes") and re.match(r"(?:and |but |so |then )?(?:who|whose|what|why|how|where|which)\b", _plain(text)):  # "Who said I should go ahead"
        return None, places
    if move in ("go", "yes", None) and waits(rest, act):
        return "if", places
    if move == "yes" and I_SEE.fullmatch(_plain(text)) or move in ("hold", "ask", "open", None) and NAMED_FIRST.match(_plain(text)):  # "Good" can also mean: I see. And when the words after "go ahead" sound like the opposite, that is worth a question.
        return "sure", places
    if move == "go" and not plain_yes(text, act, labels):
        return ("reason" if reasoned(rest, _plain(act).split()[0]) else "sure"), places
    return move, places


def _yes(said, verb):
    """Where the first yes of a sentence begins and ends. "Yes, go ahead, approve it" is one. It goes step by step, because one large pattern for this can be made very slow."""
    yes = rf"(?:{YES_WORDS.pattern}|\b{re.escape(verb)}\b(?! (?:me|us)\b)(?: (?:it|this|that|them|him|her))?)"
    first = re.search(yes, said)
    if not first:
        return None
    end, again = first.end(), re.compile(rf"\W*(?:(?:and|then|please|just|now|so|i|we|will|would)\b\W*)*{yes}")
    while more := again.match(said, end):
        end = more.end()
    return first.start(), end


def waits(text, act=""):
    """Whether the yes in these words waits for something or belongs to somebody else. A reason after the yes is none: "go ahead, she confirmed it when I called back"."""
    said = _plain(text)
    yes = _yes(said, (_plain(act).split() or ["-"])[0])
    return bool(yes and (AWAITS.match(said, yes[1]) or BORROWED.search(said[:yes[0]])))


AGAINST_IT = re.compile(r"\b(?:but|except|however|though|although|unless|if|second thoughts?|rather|better|instead|wait|hold|stop|refuse|reject|decline|deny|no way|mistake|sorry|joking|kidding|testing|sure|says?|said|dreams?|dead body|thief|attackers?|criminals?|not (?:my|our|his|her)|not (?:so |quite |really |very |yet |even )*(?:ok|okay|right|fine|good|allowed|safe|clear|possible|normal|yet|now|correct|true|enough|like this|convinced|happy))\b"
                        r"|\b(?:i|we)\b(?: \w+){0,2} not\b|^(?:not|never|do not)\b|^(?:please |first )*(?:(?:i|we) (?:will|would|want to|need to|have to|must|should|am going to) )?(?:ask|call|ring|phone|check|find out|clarify|open|show|read|see|look)\b")
REASON = re.compile(r"\s*(?:[,;:.]+|\b(?:because|since|as)\b)\s*(.+)")
NOTHING_BAD = re.compile(r"(?:no|none|nobody|nothing|neither|not (?:one|a single))\b(?! (?:way|idea|clue|thanks?|no|i|we|go|stop|sorry)\b)")


def reasoned(rest, verb):
    """Whether somebody names the go-ahead and then says why: "go ahead, no customer has ever used that address". The "no" belongs to the reason."""
    yes = _yes(rest, verb)
    if not yes or not re.search(rf"{ORDER.pattern}|\b{re.escape(verb)}\b", rest[yes[0]:yes[1]]):
        return False
    found = REASON.match(rest, yes[1]) if re.fullmatch(r"(?:(?:i|we|would|will) )*", rest[:yes[0]]) else None
    why = found[1] if found else ""
    if len(words(why)) < 3 or AGAINST_IT.search(why):
        return False
    return bool(NOTHING_BAD.match(why)) or not any(form.search(why) for form in (ODD, GONE, UNSURE)) and not OPENS.match(why)


def _decide(text, act, labels):
    said, deed = " ".join(re.sub(r"[“”\"]", " ", _plain(text)).split()), _plain(act)
    verb = deed.split()[0]
    if re.fullmatch(rf"(?:(?:yes|ok|okay|sure|then|so|and|i|we|would|will|please|just|go|ahead|the)(?: ?[,.])? ?)*(?:{re.escape(deed)}|{re.escape(verb)} (?:it|this|that|them|him|her))[.!]*", said):  # The words of the request itself.
        return "go", [], ""
    places, rest = named(said, labels)
    rest = " ".join(rest.replace(deed, " do it ").split())  # The request itself may hold such words: "Pay only the first invoice".
    doing = re.compile(rf"(?:(?:yes|ok|okay|sure|then|so|and|i|we|would|will|can|you|please|just|go|us) )*{re.escape(verb)}\b(?! (?:me|us|see|look|check)\b)")
    if verb != "open" and (start := OPENS.match(rest)) and (places or EVERY.search(rest) or LOOKS.fullmatch(rest[start.end():])) and not SAYS_NO.search(rest) and not ODD.search(rest):
        return "open", places or list(range(len(labels))), rest
    if places and re.fullmatch(r"(?:(?:it|and|please|then|the|now|also|again|record|records) ?)+", rest) or re.fullmatch(r"(?:(?:please|all|three|of|them|records|the|now) ?)+", rest) and EVERY.search(rest):
        return "open", places or list(range(len(labels))), rest
    if re.match(r"(?:is|are|was|were) not (?:that|this|it|the|there|these|those)\b", rest):  # "Isn't that suspicious" says that it is, and "it is not that suspicious" says the opposite.
        return None, places, rest
    if reasoned(rest, verb):
        return "go", [], rest
    fine = FINE.search(rest)
    rest = " ".join(FINE.sub(" ", rest).split())
    if GONE.search(rest):
        return "ask", places, rest
    if ODD.search(rest):
        return "hold", places, rest
    if re.search(rf"\b(?:(?:not|never) (?:{re.escape(verb)}|do it)|{re.escape(verb)} nothing)\b", rest):
        return "hold", places, rest
    if verb in ("block", "close", "stop", "lock", "hold") and not SAYS_NO.search(rest) and INSIDE.search(rest):  # Where the request is itself a block, to let somebody in means no.
        return "hold", places, rest
    if LETS.search(rest):
        return "go", [], rest
    if UNSURE.search(rest):
        return None, places, rest
    if REFUSES.search(doing.sub(" ", rest).strip() if verb in ("block", "stop", "hold") else rest):
        return "hold", places, rest
    if ASKS_FIRST.search(rest):
        return "ask", places, rest
    if re.fullmatch(r"(?:(?:yes|yep|yeah|yup|ok|okay|sure|fine|right|good|well) ?)+", rest):  # The answer to what? It depends on what they have read.
        return "yes", [], rest
    if SAYS_NO.search(rest) or re.search(r"\b(?:refuse|reject|decline|deny)\b", rest):  # The last guard: with a "no" anywhere nothing goes ahead.
        return None, places, rest
    if fine or doing.match(rest) or AGREES.search(rest):
        return "go", [], rest
    return ("go" if LOOKS_FINE.search(rest) and len(places) != 1 else None), places, rest  # "The log looks normal" speaks about one record and decides nothing yet.


CLOSE = 0.8  # Of the answers above this mark all fitted when we looked, and of those below two out of three.
HAPPENS = re.compile(r"\bwhat (?:now|(?:do|should) (?:i|we) do)\?$", re.I)  # A question about something that has gone wrong: "I already paid. What do I do?"


class Ears:
    """All sentences of a house, ready to listen. They are made once for each state of the lessons."""

    def __init__(self, company):
        self.teachers, self.named = company.teachers, company.scores
        self.wishes, self.moves = (Bank((name, line) for name, lines in company.house[key].items() for line in lines) for key in ("wishes", "moves"))
        self.said = company.house["moves"]
        self.own = {name: Bank((n, line) for n, item in enumerate(doc["asked"]) for line in (item["q"], *item["also"])) for name, doc in company.teachers.items()}
        self.all = Bank(((name, n), line) for name, doc in company.teachers.items() for n, item in enumerate(doc["asked"]) for line in (item["q"], *item["also"]))
        self.cases = Bank(((name, n), line) for name, doc in company.teachers.items() for n, item in enumerate(doc["asked"]) if HAPPENS.search(item["q"]) for line in (item["q"], *item["also"]))
        usual = sum(len(doc["asked"]) for doc in company.teachers.values()) / (len(company.teachers) or 1)
        self.voice = {name: (usual / len(doc["asked"])) ** 0.12 for name, doc in company.teachers.items()}  # In a search, somebody with a long list must not shout down the others.
        self.subjects = Bank(((name, n), line) for name, doc in company.teachers.items() for n, line in enumerate((doc["title"], doc["goal"], doc["cue"], *doc["knows"], *doc["when"], *doc["topics"])))

    def wish(self, text):
        """The small thing that somebody wants, and how sure that is."""
        marks = self.wishes.marks(text) if text else []
        if not marks or marks[0][1] == 1:
            return marks[0] if marks else (None, 0)
        found = self.wishes.spell(signs(text))  # A word that belongs to no wish speaks against one: "Do hackers use AI?" does not ask who is speaking.
        strange = sum(sign not in self.wishes.weight for sign in found) / (len(found) or 1)
        return marks[0][0], marks[0][1] * (1 - 0.4 * strange)

    def asked(self, teacher, text):
        """The questions of one teacher that come close, as pairs of a place and a mark."""
        return self.own[teacher].marks(text)

    def tell(self, teacher, place, mark, text):
        """An answer. When the words only come close to a question, the teacher says first which one that was. So nobody takes it for the answer to something else."""
        item = self.teachers[teacher]["asked"][place]
        return self.reply(teacher, place, text) if mark >= CLOSE else f"If you mean “{item['q']}”: {item['a']}"

    def reply(self, teacher, place, text):
        """The answer to a question on the list. "Yes" and "No" belong to the question as it stands there. Somebody who asks in another way gets the rest."""
        item = self.teachers[teacher]["asked"][place]
        short = re.match(r"(?:Yes|No|Never|Not at all|Better not|Hardly ever|Not yet)\. (?=[A-Z“])", item["a"])
        near, mark = Bank(enumerate((item["q"], *item["also"]))).marks(text)[0]
        if not short or near == 0 and mark >= CLOSE:  # Not even then when the question only comes close. A wrong "yes" is worse than none.
            return item["a"]
        return item["a"][short.end():]

    def others(self, teacher, text):
        """The same for everybody else."""
        return [(who, mark) for who, mark in self.all.marks(text) if who[0] != teacher]

    def move(self, text, act):
        """The same by similar sentences, for words that no rule knows: go, hold or ask, and how sure that is."""
        marks, (yes, no) = dict(self.moves.marks(text)), (Bank([(0, act)]).marks(text), Bank([(0, f"Do not {act[0].lower()}{act[1:]}")]).marks(text))
        for move, found in (("go", yes), ("hold", no)):
            if found and found[0][1] > max(0.5, marks.get(move, 0)) and (move == "hold") == any(sign.startswith("~") or sign == "refuse" for sign in signs(text)):
                marks[move] = found[0][1]
        ranked = sorted(marks.items(), key=lambda item: -item[1])
        if not ranked or ranked[0][1] < 0.45 or len(ranked) > 1 and ranked[0][1] < 1.08 * ranked[1][1]:
            return None, 0
        move, mark = ranked[0]
        if move != "ask" and mark < 1 and denies(text) and against(text, self.said[move]):  # "Do not hold it" is a go-ahead.
            move = "go" if move == "hold" else "hold"
        return move, mark

    def find(self, text, most=6):
        """Teachers for a free text, the best first, each with the mark of its best sentence. Several fitting sentences are a better sign than one, and the exact name of a subject is a better sign than all of them."""
        marks = {}
        for bank in (self.all, self.subjects):
            for (name, _), mark in bank.marks(text):
                marks.setdefault(name, []).append(mark)
        named = self.named(text)
        total = {name: self.voice[name] * sum(vote * mark for vote, mark in zip(VOTES, sorted(found, reverse=True))) + NAMED * min(named.get(name, 0), 6) for name, found in marks.items()}
        least = 0.72 * max(total.values(), default=0)
        return [(name, max(*marks[name], 0.3 if name in named else 0)) for name in sorted(total, key=lambda name: (max(marks[name]) < 0.999, -total[name], self.teachers[name]["seat"])) if total[name] >= least or max(marks[name]) >= 0.999][:most]
