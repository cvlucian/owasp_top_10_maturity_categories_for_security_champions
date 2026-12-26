# The ten guards

Ten teachers also work. Each guard is a small program for your own machines. It needs no account, sends nothing to us and only reads, unless the table says something else.

```
curl -fsSO https://securi.foo/securifu.pyz
python3 securifu.pyz guard titania inbox/
```

You need Python 3.11 or newer. Rosencrantz and Laertes also need the package `cryptography`, because they sign.

All guards print text, JSON or SARIF (`--format`), so their results fit into code scanning and into the academy. Exit code 0 means that the guard read everything and found nothing at the chosen level (`--fail-on`, medium by default, and never for Nathan, because what he says is advice). 1 means that it found something. 2 means that it could not do its work, or could not read a part of it, and the report names this part. In a pipeline, stop at 1 and at 2.

| Guard | What it does | It writes |
|---|---|---|
| Lady Macbeth | finds keys and passwords in files and in the git history | nothing |
| Puck | finds visitors and accounts that behave like a machine, and web servers that start a shell | nothing |
| Hamlet | puts out decoys and rings when somebody touches one | the decoys and a private list of them |
| Laertes | keeps an ordered security test inside the scope that the owner signed | a record of the test |
| Titania | shows what a document hides from people and tells an assistant | nothing |
| Vasantasena | lists what a build takes from outside and what can change there without you | nothing |
| Bottom | remembers what your agent’s tools may do and speaks up when that changes | a lock file for you to review |
| Juliet | asks at every tool call of an agent whether it is still allowed | a permission file and a record |
| Rosencrantz | seals an approval to one exact version of your files | a seal and a pair of keys |
| Nathan | reads a code base, shows where a rewrite would begin, and proposes a language or tells you to stay | nothing |

`python3 securifu.pyz guard NAME --help` shows every option.

## When a finding is fine

Sooner or later a guard reports something that you know and want to keep, for example a made-up password in a test. Lady Macbeth, Titania, Vasantasena and Nathan take a list of such findings, each with a reason. One list can serve all of them:

```
{
  "accept": [
    {"ticket": "73c10e9cef6b882fbfe767f063f67df2", "in": "tests", "why": "Made up for a test."},
    {"rule": "moving-image", "in": "examples", "why": "Nobody deploys the examples.", "until": "2027-06-30"}
  ]
}
```

```
python3 securifu.pyz guard vasantasena . --accept accepted.json
```

- `ticket` stands below each finding. It means exactly this one. When the finding changes, it comes back with a new ticket.
- `rule` stands behind the place of a finding. It means every finding of this kind there, also a new one. Lady Macbeth takes no rule, because every key needs a look of its own.
- `in` is a file or a folder, seen from the folder where the list lies. The same key in any other place is a finding again.
- `until` is the last day on which the entry counts. You may leave it out.
- A file that a guard could not read has a ticket as well. Its rule is called `not-read`.

The list counts only when you name it. A guard takes none from the files that it reads, because a stranger could send one together with the document. The report says how many findings were accepted, and with `--format json` it shows each of them with its reason. Let a second person look at every change of the list, and never let an agent write it. The academy has such a list for its own code: [tests/accepted.json](../tests/accepted.json).

In a pipeline, a pull request can change the list together with the code, and then it accepts itself. So take the list from your main branch first:

```
git fetch origin main && git checkout FETCH_HEAD -- accepted.json
```

## Meeting AI driven attack tools

Platforms such as ARTEX let one person run many attack steps at once. Microsoft found no new techniques in it, and advises defenders to look at behaviour, because names and addresses are easy to change. Four guards follow this advice.

**Puck** reads web and sign-in logs. The first limits come from what Microsoft reported about ARTEX in November 2026: more than 100 different paths and 50 client errors a minute from one address, ten different commands in five minutes from a web server. Watch your own traffic for a week, then set limits that real customers never reach.

```
python3 securifu.pyz guard puck web /var/log/nginx/access.log --follow --webhook https://chat.example/hook
python3 securifu.pyz guard puck server --service nginx
```

He reads the usual access logs of nginx, Apache and Caddy, what sshd writes about sign-ins, and one JSON object a line. When a log has lines that he does not understand, he says so and ends with 2. With IPv6, one network of the size /64 counts as one visitor.

**Hamlet** puts out keys, accounts and files that nobody has a reason to touch. A tool that tries everything touches them soon, so an alarm is worth a look at any hour. The decoys never hold a real key.

With `--webhook`, an alarm of Puck or Hamlet leaves your machine. It holds the address of the visitor, the page, the account, the path of the decoy or the command line, whatever belongs to it. Values that look like a password or a key are replaced by `***`, but not every form is known. So choose a channel that only the people on call can read. The address of the webhook is a secret as well, and other users of the machine see it in the list of processes. When the webhook does not answer, the watch goes on and every alarm still stands on standard output.

**Lady Macbeth** finds the keys that such a tool would find. She never prints a key and does not try it. Treat every find as public and revoke it first.

**Laertes** is for the other side of the same tools: a security test that you have ordered. The owner of the targets signs a sheet with hosts, ports, times and limits. `run` starts the tool behind a wall, and the only way out is a gate that connects to the signed targets. He writes down every connection and ends the test when somebody calls stop. He contains no attack tool and does not help to choose one.

### Laertes around a test tool

The tester fills in the sheet that `new` writes. The owner of the targets makes a key, reads the sheet and signs it:

```
python3 securifu.pyz guard laertes key owner.key
python3 securifu.pyz guard laertes sign bout.json --key owner.key
```

The tester starts the tool in an empty folder, as a user who owns nothing else, at best on a machine of its own:

```
mkdir bout && cd bout
python3 ../securifu.pyz guard laertes run ../bout.json --trust ../owner.key.pub -- COMMAND
```

Behind the wall the tool has no network except the gate. It can write in this folder, in a fresh `/tmp` and in folders that you name with `--write`, and nowhere else, so its home folder is read-only as well. It sees the usual variables such as `PATH` and `HOME`. Name others with `--keep`, for example the key of its model. The address of that model belongs on the sheet too, because the gate knows no exceptions.

Names are looked up once, when the bout starts. A name on the never list counts with its addresses. When it has none, or when a target shares an address with it, the bout does not start. If its addresses change often, write its networks on the list as well.

Everything that arrives at the gate gets a line in the record: a connection when it opens and when it ends, a target that was refused, and also what is no request at all. An attempt to go around the gate reaches nothing and leaves no line. `record` tells whether somebody changed a line. Keep the digest from the end of the report somewhere else, because whoever can write the file can also write a new one.

In another terminal, `stop` cuts the network, ends the tool within two seconds and says what really happened:

```
python3 securifu.pyz guard laertes stop bout.json
```

## Standing next to an agent

### Juliet as a hook in Claude Code

An agent that can write its own permission has no limits. So Juliet gets a user of her own, and the agent can only ask her. On Linux, with your own user name in place of `you`:

```
sudo useradd --system --home-dir /nonexistent --shell /usr/sbin/nologin juliet
sudo install -D -m 0644 securifu.pyz /opt/securifu/securifu.pyz
sudo install -d -o juliet -g juliet /etc/securifu
sudo -u juliet python3 -I /opt/securifu/securifu.pyz guard juliet new --permission /etc/securifu/juliet.json
sudoedit /etc/securifu/juliet.json
sudo visudo -f /etc/sudoers.d/juliet
```

The last file gets two lines. They allow the question and the word stop, and nothing else:

```
you ALL=(juliet) NOPASSWD: /usr/bin/python3 -I /opt/securifu/securifu.pyz guard juliet hook --permission /etc/securifu/juliet.json
you ALL=(juliet) NOPASSWD: /usr/bin/python3 -I /opt/securifu/securifu.pyz guard juliet stop --permission /etc/securifu/juliet.json
```

Then the hook. In `/etc/claude-code/managed-settings.json` a project cannot switch it off:

```json
{
  "hooks": {
    "PreToolUse": [
      { "matcher": "*", "hooks": [{ "type": "command", "timeout": 30, "command": "sudo -n -u juliet /usr/bin/python3 -I /opt/securifu/securifu.pyz guard juliet hook --permission /etc/securifu/juliet.json || exit 2" }] }
    ]
  }
}
```

Keep `|| exit 2` at the end. Claude Code goes on after every other exit code, and also when a hook takes longer than its `timeout`. Juliet answers within ten seconds or holds the call.

The same line with `stop` in place of `hook` withdraws the permission at once. `resume` gives it again and needs your password. Type it in another terminal than the one of the agent and close with `sudo -k`, because sudo remembers a password for some minutes.

She answers go, ask or hold. The strictest rule that fits wins. When the permission is missing, has ended, was changed or cannot be read, or when the record does not fit, nothing goes. A rule that asks or holds also fits when its field is missing, so name the tool in it exactly. Calls that a person was asked about count for `limit`, `sum` and `once` as well.

A shell knows many spellings for the same command, so a pattern for forbidden commands can be written around. A short list of allowed commands is better: let these through and ask about all others. The permission that `new` writes does this. For other tools, `only` names every field that a call may have. A field that is not named holds the call, so a hidden copy of a mail does not slip through.

### Bottom, Titania and Vasantasena

**Bottom** in a pipeline, after somebody has reviewed and committed the lock file:

```
python3 securifu.pyz guard bottom check --skills .claude/skills --server "npx -y some-server@1.2.3"
```

The lock file shows what every tool says and what it may do. Read these words when you pin, because Bottom himself knows only some forms of hidden orders. After that, any difference counts.

**Titania** before a document goes to an assistant. She opens web pages, Markdown, mails, PDF, zip archives and the files of Word, Excel, PowerPoint and LibreOffice, also when one of them lies in another. The content decides what a file is, not its name. Any other text she reads as it stands. What she cannot read is named in the report. `--clean` prints only what a person would see on a usual wide screen, so you can give the assistant this text and keep the document. The words of a PDF page come in the order in which they stand on the page. An Excel sheet comes row by row with the numbers that Excel keeps, so a date is a number there.

**Vasantasena** once a week over each repository, and before you add a dependency. She reads pipelines (GitHub, Gitea, Forgejo, GitLab, CircleCI, Azure and Bitbucket), Dockerfiles, compose and Kubernetes files, npm and Python packages, the hooks of pre-commit, shell scripts, Makefiles, and the MCP servers and hooks in the settings of agents. At the end she says how many files of each kind she read, and she names build files of other kinds, for example `Cargo.lock` or a `Jenkinsfile`, because she does not read them.

## Before a release

The person who has reviewed the files seals them. The pipeline checks the seal directly before the release, in a place where nobody else can write:

```
python3 securifu.pyz guard rosencrantz seal --key ana.key --by Ana --author Cy --what "release 4.2" dist
python3 securifu.pyz guard rosencrantz check --trust ana.key.pub dist
```

A second person adds their name with the same command, a key of their own and the public key of the first person:

```
python3 securifu.pyz guard rosencrantz seal --key bo.key --by Bo --trust ana.key.pub --what "release 4.2" dist
python3 securifu.pyz guard rosencrantz check --trust ana.key.pub --trust bo.key.pub --need 2 dist
```

**Rosencrantz** then shows what the first person has signed. He adds no name when the files are different now, when the approval names Bo as the author, or when it counts for longer than the `--days` of the second person.

The seal covers every file, folder and link: the content, the type, and whether it can be started. He leaves out a `.git` folder directly in what you seal, and the seal itself when it lies there. The signed text names both, and every check says so.

## Before a rewrite

**Nathan** reads the code base and answers three questions: is there a reason to leave the language, where would a rewrite begin, and in what.

```
python3 securifu.pyz guard nathan .
```

He counts the languages. He looks for places where a language lets mistakes through, such as copies without a limit, objects that a stranger can build and text that becomes code. He looks for parts that read data from outside, and for rules that only the code knows, such as “do not remove, only for customer 17”. Then he names the parts where a rewrite pays first: dangerous, read from outside, small, and with few others that depend on them. When he finds no danger, he says so and proposes to stay.

He guesses what a part is for and what should get better. You know it, so tell him:

```
python3 securifu.pyz guard nathan . --part device --gain memory --no-pause --new ready
```

`--new` says how new the language may be. `ready` means that others have run it for years. `young` also allows languages such as Gleam or Mojo. `research` also allows experiments such as Rattle, Zig or Carbon, always with a warning next to them. Two switches print a text and nothing else: `--agent` prints what to tell a coding agent about the first part, and `--own` prints a brief for a small language that does not exist yet.

The register of languages is in `securifu/guards/tongues.py`, with the state of each language, its source and the day when we last looked. New languages change quickly, so look at the source as well.

## What they cannot do

Read this part before you rely on a guard.

- **Juliet**: she sees the tool calls that the client shows her, not what a program does after it has started. She holds nothing when the agent can write her files, end her hook or change the settings of its client. The set-up above closes the first way. For the others, let the agent work as a user or on a machine that has little to lose.
- **Rosencrantz**: take the trusted public keys from outside the branch that you release. Otherwise whoever changes the files can change the keys too. The names in a seal are what the signer wrote. The key is the proof, the name is not. The owner of a file, its times and its extended attributes are not a part of the seal. What changes after the check goes unseen.
- **Laertes**: the wall needs Linux 5.12 or newer with user namespaces, on x86_64. The part for aarch64 is written and has not been tried on a real machine. Where the wall cannot stand, he does not start. With `--no-wall` a tool can leave the scope.
- **Laertes, behind the wall**: the tool can read every file of its user and send it to a signed target. He sees connections and not what is said in them: one connection can carry thousands of requests, and several sites behind one address look the same to him. So let the target limit the load as well. Do not start or trust anything that the tool left in its folder. He sets no limits for memory, disk space or processes, and a flaw in the kernel is still a way out. Programs that need local sockets, such as `tmux`, do not work there, and a browser needs its own sandbox switched off.
- **Puck**: a patient visitor who stays under the limits is not seen, and neither is one who spreads the work over many addresses. Behind a proxy, let the log name the visitor, otherwise all of them look like one. `signin` counts what sshd calls Failed and Accepted, so a server that allows keys only shows him little. `server` looks at what runs at this moment and misses commands that live for a blink. On a developer machine, name your web server with `--service`, because `node` and `java` count as servers by default.
- **Hamlet**: watching files needs Linux, and a decoy that somebody has moved or deleted is no longer watched after its alarm. In logs he finds a mark in capitals or with `%61` for a letter, but not every way to write it. Leave the decoys out of backups and virus scans, or they ring every night. Tell one or two people where they are.
- **Titania**: a screen like this helps and never catches everything. Limit what the assistant may do as well. She knows the usual ways to give orders to an assistant, most of them in English. An order in other words is no finding when people can see it, or when it stands in a comment or in the properties of a file. An order with one word in each point of a list slips through.
- **Titania, on hidden text**: she judges a web page as it looks before its scripts run. A part that a script shows later counts as hidden, and so do words for screen readers, for example “Skip to content”, because she cannot know what they are for. She does not look into pictures, sounds, fonts and styles in other files. She does not notice when something covers a text, when a mask or an animation hides it, or when white letters stand on a white picture or in a drawing. In Excel and PowerPoint she does not compare the colour of the letters with what stands behind them. `--clean` keeps such a text, and also what a page shows after a click on “More”. A PDF can be built so that another program reads other words in it. RTF, text in an old encoding, old or locked Office files, locked PDF files, rare kinds of packing, everything over 50 MB and every file that takes her longer than a minute count as not read. A scan that has its words behind the picture counts as hidden text.
- **Lady Macbeth**: she knows many forms of keys and not all. A password that looks like a normal word stays hidden from her, and so does a key inside an archive or a picture. Folders such as `node_modules` are left out and named in a note, until you name them yourself. `--history` reads every commit that a branch, a tag or the stash still leads to. Submodules, and commits that nothing leads to any more, are not among them.
- **Bottom**: he compares what a server says about its tools, and every file of a skill. He does not prove that a tool does what it says, and he does not ask for prompts and resources. A server can answer him in another way than your agent. `--server` starts the server with your rights, so do that where there is little to lose, or give him a saved list with `--tools`.
- **Vasantasena**: she reads files and starts nothing. What a script puts together while it runs, what it calls in another program and what a program fetches by itself stays unseen. Two things are never on her list, because nearly every build has them: the machine that a pipeline service provides, and the packages of the operating system. A bare `npx tool` counts as a tool from your lock file. When a script compares a digest anywhere, she takes all its downloads for checked. For yarn, pnpm, uv and Poetry she sees that a lock file is there and does not read it. With `--age` she asks npm and PyPI for dates, so the names of your direct dependencies leave your machine, 200 at most. Without it she stays offline.
- **Nathan**: he counts words and does not understand the program. A dangerous place that looks harmless stays unseen, and a harmless one can stand on his list. He guesses what a part is for from names and calls. The number of other files that use a part comes from their import lines, so what is loaded by its name while the program runs is missing. He leaves out folders with code from others and files that a machine has written. His proposal follows from your answers and from our register, and he has not tried the language on your code. Let somebody who knows the program read his list before you decide anything.

No guard replaces your firewall, your endpoint protection or the people who look at the alarms.
