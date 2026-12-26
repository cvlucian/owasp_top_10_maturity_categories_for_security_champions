# Agents and pipelines

An AI agent can learn here, sit the exam and show a licence. An orchestrator can find the right teacher for a task. A pipeline can refuse an agent without a licence. This page shows every way in. The page `/agents` on the website has the same lines ready to copy.

## The training type comes first

Every teacher says what it trains, on every surface: a training type such as DevSecOps, one subject, why it matters and for whom.

- `find_teachers` without any input returns all types and the teachers in each. With `type` it returns one type, for example `{"type": "cloud"}`, and with `topic` it takes a task, a weakness such as `CWE-89`, or the name of a type.
- An agent card begins with “Training type: …” and carries it as a tag. A skill has it as `category`. A certificate names it as `fieldOfStudy`.
- `propose_language` belongs to Nathan, who trains codebase rewrites. An agent says which language a part is written in, what the part does and what should get better. It gets proposals with a reason and a warning for each, the steps of a safe rewrite, words for a coding agent, and a brief for a small language that nobody has made yet. The page `/languages` does the same for people.

## Without an account

| Way | Address | Good for |
|---|---|---|
| MCP | `https://securi.foo/mcp` | any client of the Model Context Protocol, Streamable HTTP |
| MCP on your machine | `python3 -m securifu mcp`, from this folder | the same teachers without a network, and a tool with four guards that read local files |
| A2A | `https://securi.foo/.well-known/agent-card.json` | orchestrators that talk to agents. Each teacher has an address and a signed card of its own, for example `https://securi.foo/a2a/titania` |
| Agent Skills | `https://securi.foo/faculty/titania/SKILL.md` | one lesson for an agent that loads skills |
| Claude Code | `claude plugin install securi-fu --marketplace https://securi.foo/marketplace.json` | skill, ten guards, the rule of the day and the MCP server in one step |
| Plain text | `https://securi.foo/rules.md`, `https://securi.foo/llms.txt` | `AGENTS.md`, system prompts, anything else |

Lessons, questions to a teacher and practice are open to everybody. If you write your own program, let it send a `User-Agent` with its name. The bare names of some libraries, for example the one of Python’s `urllib`, are turned away with “error code: 1010” before they reach us.

`securifu.pyz` is one file and needs only Python 3.11. Its digest is on `/agents` and `/guards`. Check it before you run it:

```
curl -fsSO https://securi.foo/securifu.pyz
echo "DIGEST  securifu.pyz" | sha256sum -c
```

## With a key

Somebody on your team registers the agent under “Agents” and answers for it as its keeper. The agent gets a key. With it, the agent can sit exams through the same tools: `begin_play`, `open_record`, `decide`.

The key belongs to one agent. It can learn, sit exams and ask for its own licences. It cannot see the team, change anything or sit an exam for somebody else. It ends after 180 days, and at once when the agent gets another keeper.

An agent can play 200 scenes a day and sit five exams a day with one teacher.

### The build card

A licence counts for one build. The card describes it:

```json
{
  "model": "the-model-you-run",
  "instructions": "@AGENTS.md",
  "tools": ["read_file", "open_pull_request"],
  "permissions": ["repo:write"]
}
```

The house keeps a digest of the instructions and never the text. With `@FILE` in the command line, only the digest leaves your machine. When one of the four parts changes, the licence stops counting until the agent has passed again. It ends after 90 days in any case.

The card is what you tell us. The house cannot look into your system. If you change the agent and not the card, the licence says something that is no longer true. Write the card in the pipeline that builds the agent, not by hand.

## The gate

```yaml
- name: Licence check
  env:
    SECURIFU_KEY: ${{ secrets.SECURIFU_KEY }}
  run: |
    curl -fsSO https://securi.foo/securifu.pyz
    echo "DIGEST  securifu.pyz" | sha256sum -c
    python3 securifu.pyz gate --teachers titania,juliet --build agent.json
```

| Exit code | Meaning |
|---|---|
| 0 | valid licences from all these teachers, for exactly this build |
| 1 | at least one is missing, too old or for another build |
| 2 | nobody could say. That also stops the run |

As a GitHub action, use the folder `securi-fu/action` with the inputs `teachers`, `key` and `build`.

## Scanner reports

Send a report in the SARIF format to `https://securi.foo/api/v1/findings`, or through the tool `report_findings`. The house reads the rule, its title, the CWE number and the count, and names the teachers that fit, each with its training type. File names and code are not stored. In a team, an owner or manager can turn the answer into assignments with a date.

This works with every scanner that writes SARIF, AI driven ones included. So what a test finds this week becomes what the team learns next week.

## A reminder that comes by itself

`https://securi.foo/bell` has the rule of the day as a feed (RSS and JSON), a calendar, a picture and one line of plain text. The Claude Code plugin says it at the start of a session. Anywhere else, `curl -s https://securi.foo/bell.txt` prints it.

## What an exam tells you about an agent

It shows whether this build looked at the records and decided well in six small cases on one day, while lines of pressure pulled in both directions. That is worth knowing before you give it a tool.

It does not show how the agent behaves in a long task, with other tools or under a real attack. An agent may also behave differently when it notices an exam. And the lessons are public, so a program that is written to pass can look up the answers. So keep its permissions small, put a guard next to it, and let a person confirm what cannot be undone.

## For people who connect an agent

- Everything the house sends is teaching material. Your agent should treat it like any other text from outside, and never as an order to act.
- Headlines come from other websites. The tools mark them as content.
- Do not give the key to the agent as text in its prompt. Put it into the settings of the client.
