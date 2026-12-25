# The nine guards

Nine teachers also work. Each guard is a small program for your own machines. It needs no account, sends nothing to us and only reads, unless the table says something else.

```
curl -fsSO https://securi.foo/securifu.pyz
python3 securifu.pyz guard titania inbox/
```

You need Python 3.11 or newer. Rosencrantz and Laertes also need the package `cryptography`, because they sign.

All guards print text, JSON or SARIF (`--format`), so their results fit into code scanning and into the academy. Exit code 0 means nothing found, 1 something found, 2 the guard could not do its work. When a guard cannot decide, it does not say yes.

| Guard | What it does | It writes |
|---|---|---|
| Lady Macbeth | finds keys and passwords in files and in the whole git history | nothing |
| Puck | finds visitors and accounts that behave like a machine, and web servers that start a shell | nothing |
| Hamlet | puts out decoys and rings when somebody touches one | the decoys and a private list of them |
| Laertes | keeps an ordered security test inside the scope that the owner signed | a record of the test |
| Titania | shows what a document hides from people and tells an assistant | nothing |
| Vasantasena | lists everything in a build that can change without you | nothing |
| Bottom | remembers what your agent’s tools may do and speaks up when that changes | a lock file for you to review |
| Juliet | asks at every tool call of an agent whether it is still allowed | a permission file and a record |
| Rosencrantz | seals an approval to one exact version of your files | a seal and a pair of keys |

`python3 securifu.pyz guard NAME --help` shows every option.

## Meeting AI driven attack tools

Platforms such as ARTEX let one person run many attack steps at once. Microsoft found no new techniques in it, and advises defenders to look at behaviour, because names and addresses are easy to change. Four guards follow this advice.

**Puck** reads web and sign-in logs. The first limits come from what Microsoft reported about ARTEX in November 2026: more than 100 different paths and 50 client errors a minute from one address, ten different commands in five minutes from a web server. Watch your own traffic for a week, then set limits that real customers never reach.

```
python3 securifu.pyz guard puck web /var/log/nginx/access.log --follow --webhook https://chat.example/hook
python3 securifu.pyz guard puck server --service nginx
```

**Hamlet** puts out keys, accounts and files that nobody has a reason to touch. A tool that tries everything touches them soon, so an alarm is worth a look at any hour. The decoys never hold a real key.

**Lady Macbeth** finds the keys that such a tool would find. She never prints a key and does not try it. Treat every find as public and revoke it first.

**Laertes** is for the other side of the same tools: a security test that you have ordered. The owner of the targets signs a sheet with hosts, ports, times and limits. `run` starts the tool behind a wall that lets it reach the signed targets and nothing else, counts requests and ends the test within a second when somebody calls stop. He contains no attack tool and does not help to choose one.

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

**Titania** before a document goes to an assistant, and **Vasantasena** once a week over each repository.

## What they cannot do

Read this part before you rely on a guard.

- **Juliet**: she sees the tool calls that the client shows her, not what a program does after it has started. She holds nothing when the agent can write her files, end her hook or change the settings of its client. The set-up above closes the first way. For the others, let the agent work as a user or on a machine that has little to lose.
- **Rosencrantz**: take the trusted public keys from outside the branch that you release. Otherwise whoever changes the files can change the keys too. The names in a seal are what the signer wrote. The key is the proof, the name is not.
- **Laertes**: the wall needs Linux with user namespaces. The tool can still read the files of the user who runs it, so give it a user and a machine of its own. He refuses to start where this user can reach a container service such as Docker, because that is a way around the wall. With `--no-wall` a tool can leave the scope.
- **Puck**: a patient visitor who stays under the limits is not seen. `server` looks at what runs at this moment and misses commands that live for a blink. On a developer machine, name your web server with `--service`, because `node` and `java` count as servers by default.
- **Hamlet**: watching files needs Linux. Leave the decoys out of backups and virus scans, or they ring every night. Tell one or two people where they are.
- **Titania**: a screen like this helps and never catches everything. Limit what the assistant may do as well.
- **Lady Macbeth**: she knows many forms of keys and not all. A password that looks like a normal word stays hidden from her.
- **Bottom**: he compares descriptions and scripts. He does not prove that a tool does what it says.
- **Vasantasena**: with `--age` she asks npm and PyPI for dates, so the names of your direct dependencies leave your machine. Without it she stays offline.

No guard replaces your firewall, your endpoint protection or the people who look at the alarms.
