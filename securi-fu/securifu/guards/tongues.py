"""Which language next? The register behind Nathan, and the rules by which he proposes one.

The register is short on purpose. It holds the languages that a rewrite often leads to, a few new ones that are
worth watching, and some that do one job only. The state of each is what its own makers say about it.

`advise` answers from the rules in this file and from nothing else: the same answers give the same proposal, and
nothing is sent anywhere. `own` writes a brief for a small language that does not exist yet.
"""

CHECKED = "2026-12-26"

STATES = {
    "ready": ("Proven in daily use", "Many teams have used it for years, and old code keeps working."),
    "young": ("Young or rare", "It can be used, but few people have years of experience with it."),
    "research": ("An experiment", "It is before version 1, or its own makers say that it is not for real systems yet."),
}
NEW = {"ready": "Only languages that are proven in daily use", "young": "Also young ones, for one part", "research": "Also experiments, away from real data"}

# The language of today: its name in a sentence, whether it still gets updates, whether it looks after memory, how it is checked (0 to 2) and how fast it runs (0 to 2)
NOW = {
    "c": ("C", True, False, 0, 2), "cpp": ("C++", True, False, 1, 2), "objectivec": ("Objective-C", True, False, 1, 2), "delphi": ("Delphi or Pascal", True, False, 1, 2),
    "fortran": ("Fortran", True, False, 1, 2), "cobol": ("COBOL", True, False, 0, 1), "vb": ("Visual Basic 6", False, True, 0, 1), "perl": ("Perl", True, True, 0, 0),
    "php": ("PHP", True, True, 0, 0), "python": ("Python", True, True, 0, 0), "ruby": ("Ruby", True, True, 0, 0), "javascript": ("JavaScript", True, True, 0, 1),
    "typescript": ("TypeScript", True, True, 2, 1), "java": ("Java", True, True, 1, 1), "kotlin": ("Kotlin", True, True, 2, 1), "csharp": ("C#", True, True, 1, 1), "go": ("Go", True, True, 1, 1),
    "swift": ("Swift", True, True, 2, 2), "rust": ("Rust", True, True, 2, 2), "ada": ("Ada", True, True, 2, 2), "other": ("another language", True, False, 0, 1), "none": ("nothing yet", True, True, 2, 0),
}
RARE = {"cobol", "vb", "perl", "fortran", "delphi", "ada", "objectivec"}  # Fewer people learn these every year.

PARTS = {
    "service": "A service on a server", "library": "One part inside a native program", "device": "Firmware or a driver", "iphone": "An app for iPhone", "android": "An app for Android",
    "page": "What runs in the browser", "tool": "A tool or a script", "data": "Numbers, data or machine learning", "batch": "A run over many records at night", "rules": "Rules where a mistake is unthinkable",
}
GAINS = {
    "memory": "An end to mistakes with memory", "mistakes": "Mistakes that show before the program runs", "support": "A platform that still gets updates", "people": "People who can look after it",
    "speed": "More speed", "proof": "A proof that it follows the rules", "taste": "We like another language better",
}
PAUSES = {"yes": "Yes, a short pause hurts nobody", "no": "No, it has to answer in time, always"}
WRITERS = {"people": "People", "agents": "Mostly AI agents, and people review"}
JOB = {  # Why a language suits a part, as the end of a sentence
    "service": "a service that answers many requests", "library": "one part inside a native program", "device": "firmware and drivers", "iphone": "apps for iPhone", "android": "apps for Android", "page": "the browser", "tool": "small tools",
    "data": "numbers and data", "batch": "long runs over records", "rules": "rules that have to hold",
}


def _of(name, state, memory, fits, near, checked, fast, people, good, mind, source, proof=False, teacher=None, job=()):
    return {"name": name, "state": state, "memory": memory, "fits": fits, "near": near, "checked": checked, "fast": fast, "people": people, "good": good, "mind": mind, "source": source, "proof": proof, "teacher": teacher, "job": job}


# job: a language for one job only, and what it helps against.
# memory: who looks after it. compiler: the compiler, without a pause. counts: the program counts, without a pause. collector: with short pauses. proof: a proof. you: you.
LANGUAGES = {
    "rust": _of("Rust", "ready", "compiler", {"library": 3, "device": 3, "service": 1.5, "tool": 2, "data": 2, "page": 1, "batch": 1}, {"c", "cpp", "python", "javascript", "typescript"}, 2, 2, 3,
                "The compiler refuses most mistakes with memory and with threads, and nothing has to pause.", "The first months are slow, and every unsafe block needs a second pair of eyes.", "https://github.com/rust-lang/rust/blob/main/RELEASES.md", teacher="nora"),
    "go": _of("Go", "ready", "collector", {"service": 3.5, "tool": 3, "batch": 2}, {"c"}, 1, 1, 4,
              "Small, quick to learn, and made for services with many requests at once.", "Threads can still get in each other’s way, so test with the race detector.", "https://go.dev/doc/go1compat", teacher="hotspur"),
    "java": _of("Java", "ready", "collector", {"batch": 3, "service": 3, "rules": 1}, {"kotlin", "cobol"}, 1, 1, 5,
                "It runs for decades, and there are people and tools for everything.", "Old habits come along, for example objects that are rebuilt from bytes of strangers.", "https://dev.java/", teacher="figaro"),
    "kotlin": _of("Kotlin", "ready", "collector", {"android": 3, "service": 3, "batch": 2}, {"java"}, 2, 1, 3,
                  "It lives next to Java, file by file, and the type says whether a value can be missing.", "Values that come from Java can still be missing.", "https://kotlinlang.org/docs/java-interop.html", teacher="figaro"),
    "csharp": _of("C#", "ready", "collector", {"service": 3, "batch": 2, "tool": 2, "iphone": 1, "android": 1}, {"vb"}, 1, 1, 4,
                  "At home in the world of Windows and Visual Basic, and it runs on Linux as well.", "Switch on the checks for missing values from the first day.", "https://learn.microsoft.com/en-us/dotnet/csharp/", teacher="bracknell"),
    "swift": _of("Swift", "ready", "counts", {"iphone": 3, "library": 1, "service": 1}, {"objectivec", "c", "cpp"}, 2, 2, 3,
                 "It lives next to Objective-C and C in one app, and the compiler checks missing values and threads.", "Away from Apple’s systems, there are fewer libraries and fewer people.", "https://www.swift.org/", teacher="autolycus"),
    "typescript": _of("TypeScript", "ready", "collector", {"page": 3, "service": 2, "tool": 1}, {"javascript"}, 2, 1, 5,
                      "It lives next to JavaScript, file by file, and many mistakes show before the program runs.", "The types are gone while it runs, so check everything that comes from outside.", "https://www.typescriptlang.org/", teacher="viola"),
    "python": _of("Python", "ready", "collector", {"data": 3, "tool": 2, "batch": 2}, {"c", "cpp", "fortran", "rust"}, 0, 0, 5,
                  "Quick to write and to read, with a library for nearly everything.", "Long loops are slow, and nobody checks the types unless you ask for it.", "https://docs.python.org/3/", teacher="cleopatra"),
    "spark": _of("SPARK", "ready", "proof", {"rules": 3, "device": 2, "library": 1}, {"c", "ada"}, 2, 2, 1,
                 "Made for systems that must not fail. You can prove that whole kinds of mistakes cannot happen, up to the rules themselves.", "Few people know it, and the tools come from very few companies.", "https://github.com/AdaCore/spark2014", proof=True),
    "elixir": _of("Elixir", "ready", "collector", {"service": 1}, {"gleam", "erlang"}, 0, 1, 2,
                  "Thousands of small processes, and when one of them falls, a watcher starts it again.", "Few people know it, and it checks types only in part.", "https://elixir-lang.org/"),
    "mojo": _of("Mojo", "young", "compiler", {"data": 3}, {"python"}, 2, 2, 1,
                "It looks like Python, lives next to it and runs close to the machine, also on graphics processors.", "Version 1 came out in August 2026, and one company makes it.", "https://www.modular.com/blog/modular-26-5-mojo-1-0-is-here"),
    "gleam": _of("Gleam", "young", "collector", {"service": 1, "page": 1}, {"elixir", "erlang", "javascript"}, 2, 1, 1,
                 "Small and strict, at home where Elixir runs, and it can become JavaScript.", "A small community, and few libraries.", "https://gleam.run/"),
    "dafny": _of("Dafny", "young", "collector", {"rules": 3}, {"csharp", "go", "python", "java", "javascript", "typescript"}, 2, 1, 1,
                 "You write down the rules, a checker proves them, and the result becomes C#, Go, Python, Java or JavaScript.", "Proofs need patience, and few people know it.", "https://github.com/dafny-lang/dafny", proof=True),
    "lean": _of("Lean 4", "young", "counts", {"rules": 2}, {"c"}, 2, 1, 1,
                "A language for proofs in which you can also write programs.", "It was made for mathematics, and that is how it feels.", "https://github.com/leanprover/lean4", proof=True),
    "cedar": _of("Cedar", "young", "compiler", {"service": 1.5}, {"rust", "java", "kotlin", "go", "javascript", "typescript"}, 2, 2, 1,
                 "A small language for one job: who may do what. You keep it next to your program and let a checker read it.", "It only answers questions about permissions. The rest stays where it is.", "https://github.com/cedar-policy/cedar", proof=True, job=("mistakes", "proof")),
    "everparse": _of("EverParse", "young", "proof", {"library": 2}, {"c", "cpp", "rust"}, 2, 2, 1,
                     "You describe a format, and it makes a proven reader for it in C or Rust.", "It only reads and writes formats, and somebody has to describe them.", "https://github.com/project-everest/everparse", proof=True, job=("memory", "mistakes", "proof")),
    "wuffs": _of("Wuffs", "research", "proof", {"library": 2}, {"c", "cpp"}, 2, 2, 1,
                 "A small language for one job: reading files from strangers. What compiles cannot read behind the end, and it becomes C.", "The last stable version is 0.3 from 2023, and newer ones may break your code.", "https://github.com/google/wuffs", job=("memory", "mistakes")),
    "catala": _of("Catala", "research", "collector", {"rules": 1, "batch": 1}, {"c", "python", "java"}, 2, 1, 1,
                  "A small language for one job: laws about taxes and benefits. The sentence and the code stand side by side.", "It was made for one field, and it is changing.", "https://github.com/CatalaLang/catala", job=("mistakes",)),
    "zig": _of("Zig", "research", "you", {"device": 2, "library": 2, "tool": 1}, {"c", "cpp"}, 1, 2, 2,
               "A small language that can also compile your C, so a project can move step by step.", "It is before version 1, so your code has to change with it. Memory stays your own work.", "https://ziglang.org/download/0.16.0/release-notes.html"),
    "carbon": _of("Carbon", "research", "you", {"library": 2}, {"cpp"}, 1, 2, 1,
                  "Made to take over C++ code step by step, in both directions.", "Its makers call it an experiment that is not ready for use.", "https://github.com/carbon-language/carbon-lang"),
    "hylo": _of("Hylo", "research", "compiler", {"library": 1}, set(), 2, 2, 1,
                "It wants to give you the safety of Rust with simpler rules.", "The compiler is being written anew, so it is something to read about.", "https://github.com/hylo-lang/hylo-new"),
    "roc": _of("Roc", "research", "counts", {"tool": 1, "service": 1}, set(), 2, 2, 1,
               "A small, fast language in which functions cannot change things behind your back.", "Version 0.1 has only just come out.", "https://github.com/roc-lang/roc"),
    "verus": _of("Verus", "research", "compiler", {"rules": 2, "library": 2, "device": 1}, {"rust"}, 2, 2, 1,
                 "It proves that code in Rust does what you have written down.", "Its makers say that features may be broken or missing.", "https://github.com/verus-lang/verus", proof=True),
    "rattle": _of("Rattle", "research", "proof", {"rules": 2, "tool": 2}, set(), 2, 2, 1,
                  "Close to Rust. You write down what a function promises, and a checker proves it down to the machine code.", "Its makers call it a research preview with known holes, and they do not maintain it. It makes whole programs for Linux on x86-64, and no part inside another program.", "https://github.com/anthropics/rattle", proof=True),
}

MEMORY = {"compiler": "The compiler checks who owns each piece of memory.", "counts": "The program counts who still uses a piece of memory, so nobody has to free it by hand.", "collector": "The language looks after memory by itself.",
          "proof": "A proof shows that no access can go wrong."}

FIRST = {  # What helps before anybody changes the language, or instead of it
    ("memory", "native"): "Switch on what your compiler offers: bounds checks in the standard library, all warnings, and tests with a sanitizer. That also protects the part that stays.",
    ("memory", "other"): "Find out whether your language looks after memory by itself. If it does, stay with it, and look at the native parts that it calls.",
    ("memory", "cobol"): "Switch on the check of table limits, which is called SSRANGE on many compilers, and run your tests with it. It finds what is read or written behind the end of a table.",
    ("mistakes", "python"): "Add types to the functions that others call, and let a checker read them in the pipeline.",
    ("mistakes", "php"): "Add types to the functions that others call, and let a checker read them in the pipeline.",
    ("mistakes", "javascript"): "TypeScript can check your JavaScript as it is. Begin with that, and move single files later.",
    ("mistakes", "csharp"): "Switch on the checks for missing values, and treat their warnings as mistakes.",
    ("mistakes", ""): "Let a checker read the code in the pipeline, and look at the mistakes of the last year. Ask which of them another language would have stopped.",
    ("speed", ""): "Measure first. Mostly a small part takes most of the time, and only this part needs another language.",
    ("proof", ""): "Write the rules down as sentences, and let the people who need them confirm each one. Nobody can prove a rule that nobody has written down.",
    ("support", ""): "Find out what exactly has ended: the language, its tools, or the system below it.",
    ("people", ""): "Talk to the people who still know the program, and write their odd rules down as examples.",
    ("new", ""): "Ask whether you need a program of your own. Perhaps a finished one does it already.",
}
NEAR = {("java", "cobol"): "On many mainframes, COBOL and Java can call each other, so one part can move while the rest stays."}
STEPS = ("Collect the rules that only the code knows, and let somebody confirm them.", "Choose one part with a small border that reads data from strangers.", "Write examples for what the old part does today, odd cases too.",
         "Write the new part, and put it next to the old one.", "Give both the same requests, and explain every difference.", "Switch over, and keep the way back open for a month.", "Delete the old part, then choose the next one.")

OWN = {  # A small language that nobody has made yet: its name, the idea, what nobody can write in it, and which existing ones to read first
    "library": ("a language for formats", "You describe each field, its length and what may follow. The reader is made from this description, so nobody writes a check of a length by hand.",
                ("reading behind the end", "a length that a stranger chose and nobody checked", "a sum that overflows in silence"), ("wuffs", "everparse"), "rust"),
    "service": ("a language for permissions", "Each action names who may do it, and on what. What nobody has allowed is refused.",
                ("an action without a permission", "two rules that contradict each other", "an answer that shows more than was asked for"), ("cedar",), "go"),
    "rules": ("a language for rules", "The sentence from the rule book stands next to the line that carries it out. People who know the rules can read both.",
              ("a case that no rule covers", "two rules that contradict each other", "a number without a unit"), ("catala", "dafny", "rattle"), "spark"),
    "device": ("a language for states", "All states of the device stand in one table, with everything that can happen in each of them.",
               ("a state that nobody can leave", "an event that nobody answers", "memory that grows while it runs"), ("spark", "verus"), "rust"),
    "batch": ("a language for records and sums", "Each amount has a currency and a number of places, and each run ends with sums that have to agree.",
              ("an amount without a currency", "a record that counts twice", "a run that stops in the middle and says nothing"), ("catala", "dafny"), "java"),
    "data": ("a language for tables with units and origin", "Each column says its unit, where it comes from and what it may be used for.",
             ("metres added to miles", "a column that is used for something it was not given for", "a missing value that counts as zero"), ("mojo", "dafny"), "python"),
    "iphone": ("a language for screens and rights", "Each screen names the data that it shows and the rights that it needs.",
            ("a screen that asks for more than it needs", "a secret that is stored in the open", "a link from outside that starts an action"), ("cedar",), "swift"),
    "page": ("a language for pages in which text stays text", "What people have typed is always text. Only what you mark yourself can become a part of the page.",
             ("text from outside that becomes code", "a request to an address that nobody has named", "a form that nobody checks on the server"), ("gleam",), "typescript"),
    "tool": ("a language for commands", "Each command names the files that it reads, the files that it writes, and what it may start.",
             ("a command that deletes more than it names", "a file name that becomes a command", "a step that fails in silence"), ("roc",), "go"),
}

OWN["android"] = (*OWN["iphone"][:4], "kotlin")


def known(**given):
    """Refuse an answer that is not on the list. Returns the first wrong name, or an empty text."""
    lists = {"now": NOW, "part": PARTS, "gain": GAINS, "pause": PAUSES, "new": NEW, "by": WRITERS}
    return next((name for name, value in given.items() if value not in lists[name]), "")


def _why(name, now, part, gain, pause, by):
    tongue, out = LANGUAGES[name], []
    if now in tongue["near"]:
        out.append(NEAR.get((name, now)) or f"It works together with {NOW[now][0]} in one program, so one part can move while the rest stays.")
    if gain == "memory":
        out.append(MEMORY[tongue["memory"]])
    elif gain == "mistakes":
        out.append("Many mistakes show before the program runs.")
    elif gain == "speed" and tongue["fast"] > (NOW[now][4] if now != "none" else 0):
        out.append("It runs close to the machine." if tongue["fast"] == 2 else "It is quick enough for most work." if now == "none" else "It is much faster than what you have.")
    elif gain == "proof":
        out.append("You can prove your rules, and not only test them.")
    elif gain == "people" and tongue["people"] > 3:
        out.append("Many people know it.")
    elif gain == "support":
        out.append("It gets updates, and somebody answers for them." if tongue["state"] == "ready" else "It gets updates.")
    if by == "agents" and tongue["proof"]:
        out.append("You write down what has to be true, and the checker looks whether the code of the agent keeps to it.")
    elif by == "agents" and tongue["checked"] == 2:
        out.append("Its compiler reads every line that an agent writes, and it does not get tired.")
    if pause == "no":
        out.append("It never stops to clean up.")
    if tongue["fits"].get(part, 0) > 1 and len(out) < 3:
        out.append(f"It suits {JOB[part]}.")
    return out or ["It can do this work as well."]


def _fitting(now, part, gain, pause, by):
    """Every language that can do this work, the best first."""
    _, _, _, checked, fast = NOW[now]
    out = []
    for name, tongue in LANGUAGES.items():
        if name == now or part not in tongue["fits"] or name == "spark" and now == "ada" and gain != "proof":
            continue
        if pause == "no" and tongue["memory"] == "collector" or gain == "memory" and tongue["memory"] == "you" or gain == "proof" and not tongue["proof"]:
            continue
        if tongue["job"] and gain not in tongue["job"] or gain in ("people", "support") and tongue["people"] < 3:
            continue
        if gain == "mistakes" and tongue["checked"] <= (0 if now == "none" else checked) and tongue["checked"] < 2 or gain == "speed" and tongue["fast"] <= min(fast, 1):
            continue
        points = 2 * tongue["fits"][part] + (3 if part in ("service", "batch", "tool") else 5) * (now in tongue["near"]) + tongue["people"] * (1.5 if gain in ("people", "support") else 0.5)  # A service can move as a whole.
        points += {"mistakes": tongue["checked"], "speed": 2 * tongue["fast"], "memory": tongue["memory"] == "compiler"}.get(gain, 0) + (1.5 * tongue["checked"] + 3 * tongue["proof"]) * (by == "agents") - 3 * bool(tongue["job"])
        out.append((-points, -tongue["checked"], name))
    names = [name for *_, name in sorted(out)]
    return [name for name in names if name != "java" or "kotlin" not in names[:names.index("java")] or now == "kotlin"][:9]  # Two from one house are no choice.


def _card(name, now, part, gain, pause, by):
    tongue = LANGUAGES[name]
    return {"id": name, "name": tongue["name"], "state": tongue["state"], "good": tongue["good"], "why": _why(name, now, part, gain, pause, by), "mind": tongue["mind"], "teacher": tongue["teacher"], "source": tongue["source"], "one_job": bool(tongue["job"])}


def advise(now="c", part="library", gain="memory", pause="yes", new="young", by="people"):
    """What Nathan proposes, and why. Staying is a proposal as well."""
    if wrong := known(now=now, part=part, gain=gain, pause=pause, new=new, by=by):
        raise ValueError(wrong)
    home, alive, safe, checked, fast = NOW[now]
    home = "your language" if now == "other" else home
    core = gain == "proof" and part not in ("rules", "library", "device")  # Nobody proves a whole service. The rules inside can be proved.
    asked, part = part, "rules" if core else part
    names, stay = _fitting(now, part, gain, pause, by), ""
    first = FIRST.get((gain, now)) or FIRST.get((gain, "native") if gain == "memory" and not safe else (gain, "")) or ""
    if now == "none":
        first = FIRST["new", ""]
    elif gain == "taste":
        stay, first = f"Stay with {home}. Taste is no reason for a rewrite. Everybody would work for a year, and nobody would notice.", "Write down what really hurts: a platform without updates, a program that nobody can repair, or mistakes that keep coming back. Then ask me again."
    elif gain == "memory" and safe:
        stay, first = f"Stay with {home}. It looks after memory already. The danger sits in the native parts that it calls.", "List the libraries that are written in C or C++, update them first, and keep the border to them narrow."
    elif gain == "support" and alive and now != "other":
        stay, first = f"Stay with {home}. There is a version of it that gets updates, and an update costs much less than a rewrite.", "Go to the next supported version, one step at a time, with your tests in between."
    elif gain == "people" and alive and now not in RARE and now != "other":
        stay, first = f"Stay with {home}. Many people know it. What they cannot read is this one program.", "Write its rules down, add tests, and give the worst part a clear border. After that, new people find their way."
    elif gain == "speed" and part in ("iphone", "android") and now != "none" and fast < 2:
        stay, first = f"Stay with {home}. An app mostly waits for the network and for the screen, and another language changes neither.", "Measure it on an old phone. If one heavy step remains, such as work on pictures, write only this step as a native part."
    elif gain == "speed" and fast == 2:
        stay, first = f"Stay with {home}. It runs close to the machine already, and another language does not make it faster.", "Measure where the time goes. Mostly it is waiting, or one loop that does too much."
    elif gain == "mistakes" and checked == 2 and now != "none":
        stay, first = f"Stay with {home}. It is one of the strict ones already. What slips through now is a rule and not a type.", "Write a test for each rule that went wrong last year. If one of them must never go wrong again, ask me about a proof."
    if stay:
        names = [name for name in names or _fitting(now, part, "mistakes", pause, by) if now in LANGUAGES[name]["near"] and not LANGUAGES[name]["job"]]
    room = list(NEW).index(new)
    order = list(STATES)
    proven = [name for name in names if LANGUAGES[name]["state"] == "ready"][:2 if stay else 3]
    newer = [name for name in names if 0 < order.index(LANGUAGES[name]["state"]) <= room]
    newer = newer[:1] if stay else newer[:2] + [name for name in newer[2:] if new == "research" and LANGUAGES[name]["state"] == "research" and all(LANGUAGES[other]["state"] != "research" for other in newer[:2])][:1]
    watch = [name for name in names if order.index(LANGUAGES[name]["state"]) > room][:2]
    chosen = [_card(name, now, part, gain, pause, by) for name in proven + newer]
    if stay:
        verdict, title = "stay", stay.split(".")[0] + "."
        text = stay.split(".", 1)[1].strip() + (f" For new parts, {' or '.join(LANGUAGES[name]['name'] for name in proven)} can live next to it." if proven else "")
    elif not proven and not newer:
        verdict, title, text = "none", "I know no language that fits all of this.", "Let one wish go: the pause, the proof, or the rule that it has to be proven in daily use. Then ask me again."
    elif core:
        verdict, title, text = "core", f"Take the rules out, and prove only these, for example in {LANGUAGES[(proven + newer)[0]]['name']}.", "Nobody proves all of it. The rules are a small part, and they can live behind a narrow border."
    elif now == "none":
        verdict, title, text = "new", f"Begin with {LANGUAGES[(proven + newer)[0]]['name']}.", "Write one small part from end to end first, with tests and a release. If it still feels right after that, go on."
    else:
        verdict, title, text = "part", f"Move one part to {LANGUAGES[(proven + newer)[0]]['name']}, and let the rest stay.", "Begin where the danger is greatest and the border is small. After the first part you know what the others will cost."
    if by == "agents" and verdict in ("part", "new", "core"):
        text += " Agents write faster than anybody can read, so a strict checker is worth more than a familiar language."
    elif verdict in ("part", "new") and len(proven) > 1:
        text += " If your team knows one of the others well, take that one."
    return {"asked": {"now": now, "part": asked, "gain": gain, "pause": pause, "new": new, "by": by}, "verdict": verdict, "title": title, "text": text, "first": first, "proposals": chosen,
            "later": [{"id": name, "name": LANGUAGES[name]["name"], "state": LANGUAGES[name]["state"], "good": LANGUAGES[name]["good"], "mind": LANGUAGES[name]["mind"], "source": LANGUAGES[name]["source"]} for name in watch],
            "steps": list(STEPS) if verdict in ("part", "core") and now != "none" else [], "checked": CHECKED}


def own(now="c", part="library", gain="memory"):
    """A brief for a language that does not exist yet: small, for one kind of part, and easy to leave again."""
    if wrong := known(now=now, part=part, gain=gain):
        raise ValueError(wrong)
    name, idea, never, read, base = OWN[part]
    if now in LANGUAGES or now in ("javascript",):  # It becomes what you know already, unless that is the problem.
        base = {"javascript": "typescript"}.get(now, now) if gain not in ("memory", "taste", "speed") else base
    target, home = LANGUAGES[base]["name"], NOW[now][0]
    meets = f"Your code in {home} calls the result like any other part." if now in LANGUAGES[base]["near"] or now == base or now == "javascript" and base == "typescript" else "The new part begins with a plain result, so any language can call it." if now in ("none", "other") else f"Your code in {home} and the new part talk through a small border: one call or one file, written down and checked on both sides."
    points = [
        ("The idea", idea),
        ("What nobody can write in it", f"{never[0].capitalize()}, {never[1]}, and {never[2]}. The checker refuses such a program and says why in one sentence."),
        ("What it leaves out", "Everything else. It opens no files and no connections by itself, and it has no way around its own rules."),
        ("What it becomes", f"It is translated into {target} that people can read. So tools and people are there from the first day, and you can leave the language and keep the code."),
        ("How it meets the old program", meets),
        ("Who checks the checker", "Write ten wrong programs that it has to refuse, and ten right ones that it has to accept. Keep it so small that one person can read it in a day, and let somebody from outside do that before real data comes near."),
        ("The first version", "One page of code for one real part, next to the old one for a month."),
        ("When to stop", "When a new colleague cannot read a program in it after an hour, or when the checker grows faster than the programs. Then turn the idea into a library."),
        ("What it costs", "A translator, clear messages, a guide, and people who look after it for as long as the programs live. That is why it has to stay small."),
    ]
    return {"name": name, "title": f"{name[0].upper()}{name[1:]}", "points": [{"title": title, "text": text} for title, text in points],
            "read_first": [{"id": item, "name": LANGUAGES[item]["name"], "good": LANGUAGES[item]["good"], "source": LANGUAGES[item]["source"], "state": LANGUAGES[item]["state"]} for item in read if item != now],
            "becomes": target, "agent": order_own(name, idea, never, target)}


def order_part(language, place="the part that I name", old="the old program"):
    """What to tell a coding agent that writes one part anew."""
    return "\n".join((
        f"Write one part of this program anew in {language}: {place}. The rest stays as it is.",
        "1. Read the old part. List every rule in it with its file and line, above all the odd ones: limits, refusals, numbers without a name. Show me the list, and wait for my answer.",
        f"2. Write examples for each rule, and run them against {old}. They have to pass there first.",
        "3. Write the new part behind the same border. Do not tidy up anything else.",
        "4. Give both parts the same input: the examples, and nonsense from a fuzzer. List every difference, and do not decide alone who is right.",
        "5. Never leave out a check because it looks strange. Ask me.",
        "6. Take no new dependency without naming it, its owner and its age.",
        "7. Keep the old part until I say that it may go.")) + "\n"


def order_own(name, idea, never, target):
    """What to tell a coding agent that drafts a small language."""
    return "\n".join((
        f"Draft {name}. {idea} Keep it so small that one person can read all of it in a day.",
        "1. Before you write any code, write twenty short programs in it: ten that are right, and ten that it has to refuse. Show me these first.",
        f"2. These mistakes must be impossible to write: {'; '.join(never)}.",
        "3. Write the rules of the language on two pages, in sentences that a new colleague understands.",
        f"4. Write a checker and a translator into {target}. The result has to be readable, and it opens no files and no connections by itself.",
        "5. Every refusal says in one sentence what is wrong and where.",
        "6. Test the checker with the twenty programs and with nonsense from a fuzzer.",
        "7. Say plainly what the checker does not check, and what you were not sure about.")) + "\n"
