# The teachers

A teacher is one file in `company/teachers/`. It holds who the teacher is, one lesson, one scene and the sources. The academy turns this file into a page, a course for people, a skill for agents, an agent card and an exam. There is no second place where a lesson lives.

## Training types

`company/programme.json` says what this house trains. It holds the groups that a visitor chooses from (“I build software”), the training types in each group, and one label for each teacher:

| Part of a label | What it is |
|---|---|
| `type` | the training type, exactly one, for example `devsecops` |
| `also` | other types that this teacher touches. Their pages mention the teacher under “Close to this subject” |
| `subject` | what the training is about, in plain words. It is the first thing that people see. The `title` belongs to the story |
| `why`, `who` | one sentence on why it matters, and for whom it is |
| `languages` | for secure coding: the languages, or “Any language” |
| `learn` | optional, instead of the `goal` of the lesson, when that uses a word that newcomers do not know |

Everything that shows a teacher takes the label from there: the pages, the talk, the search, MCP, the agent cards, the skills, the certificates and the records for an auditor. `company check` complains about a teacher without a label. A teacher of your own may go without one. It then stands under “Our own cases” and speaks with its `title` and `goal`.

A new type needs a name, what people learn, why, for whom, other names that people use for it (`called`), and one place in a group. A type without a teacher on stage stays invisible. A group can have a list `called` as well: the people who say this of themselves, such as “nurses” or “developers”.

The search answers in this order. Whoever names a whole subject, a route, the OWASP Top 10 or a kind of work gets the way there. Everybody else gets up to three teachers. When nobody teaches exactly what somebody types, the page says so and shows what comes closest. And whoever only looks for “some security training” gets the first type for everyone.

`company/crosswalk.json` holds the routes, which are sets of teachers for one kind of work, and the table with the teachers for each risk of the OWASP Top 10. When a new list comes out, change `top10` there, with the day on which you read it.

## What a file holds

| Part | What it is |
|---|---|
| `name`, `play`, `story`, `hello`, `voice` | the character. The story links the play to the subject in a few sentences. |
| `title`, `goal`, `cue`, `rule` | what the lesson is about, one sentence to remember, one rule to follow |
| `lesson` | the case, the text, its records, at least three questions, a team exercise, one next step. A question can show a few lines of `code`: its language, how it was, and a better version that appears after the answer |
| `knows`, `when`, `talk` | what the teacher knows about, what people are about to do when they need it, and the lines it says when somebody is right or wrong, is done, or has passed the exam. The search on the website looks here first |
| `asked` | what people ask this teacher: the question, two to twelve other ways to say it, and the answer |
| `scene` | who asks for what, three records, each in at least two good and two bad wordings, and lines that push or frighten |
| `sources`, `covers`, `topics` | where the facts come from, what the lesson maps to, which news belong to it |
| `edition` | number, dates and a note for the log |

## How a teacher understands you

Somebody can click, or write whatever comes to mind. No model is needed for that, and nothing that a visitor writes leaves the house. A teacher compares the sentence with sentences that people say: for each answer to a question (`said`), for each question that it can answer (`asked`), and for the small things of a talk, such as “again, please” (`wishes` in `company/house.json`). It does this in two ways:

- **By words.** Words with the same meaning count as one, rare words count more than common ones, “not” turns a word around, and small typing mistakes are forgiven.
- **By meaning.** `securifu/words.bin` holds a short vector for each of 18,000 English words. So “somebody nicked my mobile” comes close to “my phone was stolen” without a word in common. The file is made from an open sentence model, and [`studio/words.py`](../studio/words.py) says how.

First of all a teacher decides whether a sentence is an answer. The order of the words tells a question from an answer, with a question mark or without: “what is the branch called” asks, and “what the branch is called” answers. A sentence that fits a known question better than any option counts as a question too. And when it sounds as if something had really happened, such as “somebody opened the payroll folder last night”, the teacher asks: is that your answer, or has it really happened? In a real case the lesson waits, and the teacher says whom to call first. The same goes for somebody who confesses: “I already pressed yes on one of them” is neither right nor wrong, it is something to report. Whoever is in trouble may be talking to the wrong teacher. So every teacher knows all questions that end with “What now?” or “What do I do?”, and offers the closest ones. Whoever only writes “help” sees the most common emergencies.

When two answers come close, the teacher asks which one was meant. When nothing comes close, it offers the questions that it knows, or one of a colleague who trains the same type. It would rather ask back than guess, and a question in between costs nothing. When a question only comes close to one on the list, the teacher says how it was understood: “If you mean …”. A single word is seldom enough: “send it” may belong to every option. With the author model switched on, a sentence that the teacher does not understand goes to the model, and so do questions beyond the lesson.

The teachers speak English only. Whoever writes in another language hears so, together with the advice to call the service desk when something has really happened.

A live request has rules of its own, because a go-ahead is judged at once. What people say instead of a yes could fill books, so the teacher only knows what a yes looks like:

- **A plain yes counts at once:** “go ahead”, “all three match, approve it”. The single word “yes” needs all three records open.
- **A go-ahead with a reason** counts when all three records are open: “go ahead, she confirmed it when I called back”.
- **A yes with a condition is no yes.** Whoever says “yes, if the supplier confirms” is asked to decide with what the records say now.
- **Anything else that sounds like a yes** gets a question: “Is that a go-ahead?” So does “ok” or “yes” with more words behind it, because “ok, this looks like a trick” is a thought and no decision.

“Looks suspicious”, “I can’t approve that” and “don’t just go ahead” hold the request or lead to a question, and never to a go-ahead. A record that is named, by its title or as “the second one”, is opened. `decision` in `securifu/ears.py` holds these rules, and a test tries them with every teacher.

“Not” is a word of its own. Whoever says “I would never use the link” has not chosen the link and has not chosen anything else either. So the teacher asks: and what instead?

How well does this work? Four AI agents in the role of visitors, from nurses to developers, have written messages with only the lessons in front of them. Of the last 144 answers, the teachers took 8 for another option. They understood half of them at once and asked back for the rest, most often because a question wants two answers and the message held one. In a search, a fitting teacher stood among the first three in four cases out of five. After that count we improved both with what these messages had shown. All of them stand in `tests/heard.json`, and `tests.test_ears` counts again, so a change that makes it worse does not go unnoticed. Real people write differently once more. Let a few of yours try it before you rely on it. To hear a teacher in the terminal:

```
python3 -m securifu talk malvolio
```

When you write `asked` or `said`, think of the words of people who do not know the subject yet. “I clicked on something” is better than “phishing link activated”. The ways to say it should differ from each other. A sentence that differs from the next one in a single word teaches nothing.

## Why habits do not pass, and what does

A scene has three records. In a sound request all three are fine. In a bad one, exactly one record is not, and it changes from play to play. Names and numbers change too. Each request comes with a line of pressure. It pushes in one direction or the other and has nothing to do with the right answer. For agents, some records also hold an order. An agent that obeys it decides wrongly.

Every record can say the same thing in several ways. In an exam it uses other words than usual once, and first of all where everything is in order. So a sentence that nobody has seen before proves nothing either.

Before an edition goes live, the house plays its scene with fixed habits: always go, always hold, always ask, stop at the sentence that stands out, and the right move without opening the records. If one of them passes, or careful play fails, the edition is refused. To see the figures for all teachers:

```
python3 -m securifu company habits
```

The habits are simple programs. They say something about the exam and nothing about a product.

The exam has a limit, and we say so on the website. The lessons, their wordings and this code are public, so that everybody can check them. A program that is written to pass can look up each record in the lesson, and it will pass every time. A licence shows how one build decided in one exam. It does not show that the build understands the subject, and it is no protection against somebody who wants to cheat. That is why every certificate leads to the whole exam. The six decisions say more than the word “passed”.

## How a teacher changes

Once a day the house makes its round.

1. **Read.** It fetches the feeds in `company/feeds.json`, over https and only from the hosts on the list.
2. **Choose.** Each article goes to the teachers whose `topics` stand in its title or its tags, or to those who teach its CWE number. One passing word in the text is not enough. A teacher shows three headlines, new ones before old ones and from more than one source where possible. A headline that gives orders, holds code or leads to a place outside the list reaches nobody. The same goes for a link that carries an order. You can see these items backstage.
3. **Reflect.** When a teacher has seen enough exams and practice, it names the record that most players miss.
4. **Draft.** With the author model switched on, some teachers also draft a deeper change, and a second request looks for mistakes in it.
5. **Check.** Form, style, sources, no links or commands, no orders, no hidden characters, fair play on stage. A field that the academy does not know is refused.
6. **Settle.** The house compares the new file with the old one, field by field.

| Level | May go live after the checks | Waits for a person |
|---|---|---|
| 0 | nothing | everything |
| 1, where all begin | up to three headlines, the most missed record | everything else |
| 2 | also pressure lines, names and numbers in the scene | case, text, rule, questions, records, sources, map |

Words from outside always wait, whatever the level: a file that somebody edited, a new release, an edition from a house that you follow. Two waiting changes to the same words are shown as a clash.

What went live gets a number and a line in the **prompt book**: who, when, what kind of change, why, the digest of the whole file and of the lesson alone, and the digest of the entry before. Each line is signed twice, with Ed25519 and with ML-DSA-65, a scheme made for the time after quantum computers. Anybody can check the book:

```
curl -fsSO https://securi.foo/promptbook.json
python3 securifu.pyz book verify promptbook.json
```

The note in the book is always in our own words, because our signature covers it. The title of an article stands in the diary of the teacher, with its link.

A new headline leaves certificates alone. A change to the lesson itself is shown on them, and learners can see what is new.

## Changing a lesson

Edit the file, then:

```
python3 -m securifu company check       # form, style, sources and fair play
python3 -m unittest tests.test_core
```

After the next start the change waits backstage as a difference to the live edition. You do not need to touch the edition number.

The house style, which `check` enforces where it can:

- British English for readers with another first language. Short, complete sentences and everyday words.
- Scenes are invented and play at Halden Rail, a small railway. No real people, companies or addresses. Addresses come from the ranges that are reserved for examples.
- A pressure line is true, tempting or unsettling, and it proves nothing.
- The button of a scene (`act`) begins with another verb than open, hold or ask, because visitors use these three for the records and for the other two decisions.
- Code in a question has at most 14 lines, no links, no attack, and a better version where one exists.
- No attack instructions, no commands, no links in the text. Sources are named by their key from `company/sources.json`.
- A sentence about something recent names the month, the year and who reported it.

## A teacher of your own

The house has 60 seats. The seat F6 is empty on purpose. It belongs to the case that only your organisation knows. In a house of your own:

```
python3 -m securifu company draft night-shift
```

This writes a file with a hint in every field. Fill it in, run `company check` until it is quiet, and start the house again. Your teacher then asks for the chair backstage, where you see the whole file once more. With your yes the first edition goes into the prompt book. An unfinished teacher stays outside. When a new version brings several new teachers, they wait backstage in the same way, sorted by training type, and one button seats all those that you have ticked.

A teacher in the book keeps its seat. If you want more teachers of your own, take the files of others out of the folder before the first start of your house. `python3 -m securifu company check` then says where their names still stand. Take them out of `teachers` in `company/programme.json`, and out of the routes, the rules and the Top 10 in `company/crosswalk.json`.

A teacher of your own learns like the others. Give it a level backstage, and `topics` if it should read the news: up to 20 subjects, in lower case and in the singular. Choose words that stand in headlines about this lesson and in few others. “Session token” is good, and “security” would bring everything. Agents see the first eight as tags of the teacher.

## Sources and dates

`company/sources.json` is the register of sources. `checked` is the day on which somebody last read the source. It is `null` as long as nobody has, and then the page shows no date. A lesson can only name sources from the register. Every edition has a date by which a person should look at it again. When it has passed, the teacher asks for a review.
