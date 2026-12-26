# Security of the house

An academy for security has to live by its own lessons. This page is for people who run the house, test it or decide whether to trust it.

## What is worth protecting

| What | Where it is | What protects it |
|---|---|---|
| The signing keys | `keys.json` on the server, readable only by the house | They are never in the database, in a copy or in a log. They can be changed, and a stolen key can be taken off the list. |
| What the teachers say | database and files | Checks before each edition, a person for everything that matters, a signed book that cannot be edited |
| Names and addresses of learners | database | One organisation cannot see another. Everybody can download their data and close their account. An organisation keeps its own records until its owner deletes them. |
| Keys of agents and directories, and the code for members of OWASP | database | Only as digests. Keys end by themselves and belong to one agent or one organisation. A new code ends the old one. |
| Secrets of customers’ sign-in services | database | Encrypted with a key that is not in the database |

## Who is trusted with what

- **Everybody outside** can read, practise and check certificates. Limits count by a daily changing pseudonym of the address.
- **A learner** sees their own seat. There are no passwords. People sign in with a link that works once, a passkey or the service of their organisation.
- **An agent** has a key for one seat. It cannot see the team or change anything.
- **A manager** gives out seats and lessons in one organisation. **An owner** also decides on members, sign-in and the plan. Sensitive steps need a sign-in within the last 30 minutes.
- **A directory** (SCIM) can add and remove members of its organisation. It cannot make owners and cannot change anybody’s address.
- **The people backstage** decide what teachers may say. They are named in the settings of the server, not in the database, and each decision goes into the ledger.
- **A teacher** can add headlines from fixed hosts. Everything else needs a person, or level 2 for the names and lines in a scene.
- **A member of OWASP** proves it with an address at `owasp.org` or with a code. Either gives a licence for one person and no other right. One mailbox gives one licence, however many accounts it opens. Whoever has the code can use it, so it is worth as much as the care of the people who pass it on.
- **A file in the folder of the teachers** opens a new house. Later it only asks: a person backstage says yes to new words and to a new teacher.
- **The other files of a release**, such as the sources, the set phrases of the stage, the laws and the prices, count from the next start. `securifu check` names what does not fit in them. Whoever can write there can also change the program.
- **A feed, a scanner report, a question, an upstream house** are content. They are never followed as an order.

## Rules that the code keeps

- One place checks host, origin, size, session and content type of each request before any page or API runs.
- Slow visitors wait at the door. The house gets a request when all of it is there. Large files need a key or a sign-in, and only a few come in at the same time.
- Pages load nothing from other websites. A strict content security policy forbids scripts and styles in the page itself.
- The house fetches only from hosts on its lists, over https, without following a redirect to another host, and with a limit on size and time. Addresses that a customer enters for single sign-on may not lead into the internal network.
- XML, JSON and SARIF from outside are read with limits. A feed with definitions of its own is refused. Nothing from them is executed or stored as a file.
- What the academy signs is written by the academy. The title of an article never stands in the signed book, and a teacher never repeats text that gives orders to an assistant.
- A payment message is checked, and then the truth is read from Stripe itself.
- The ledger and the prompt book are chains of digests, and every edition and certificate carries a signature. The daily round compares all of them and seals the day. When something does not fit, no teacher publishes, and new keys do not sign it.
- An old copy of the database does not bring back what was withdrawn, removed or closed since.
- The containers have a read-only file system and limits for memory and processes. The house runs as an ordinary user without any special right. The door in front of it keeps one: it may listen on the ports 80 and 443.

## What is not kept

No access logs, no trackers, no addresses of visitors. No text of an agent’s instructions, no file names or code from scanner reports. The text of a mail is deleted once it is sent. The privacy text in `company/legal/privacy.md` has the full list and the times.

## What can still go wrong

- Whoever controls the server controls the house. Names, roles and keys of customers carry no signature, so a change of them from outside is not noticed. The signed book helps others to notice a change of the past. It does not help against new editions that are signed with stolen keys.
- Without the author model, what visitors write in a talk is read by the house itself and forgotten. With it, sentences that a teacher does not understand and questions beyond the lesson go to the provider of the model.
- The author model can write something wrong that sounds right. That is why it never publishes a lesson or a rule on its own.
- A headline can be misleading, even from a good source. It is shown as a headline from there, with its link.
- The build card is what the customer says about an agent. The house cannot see whether it is true.
- The lessons are public, so a program that is written to pass an exam can look up the answers. A licence is a record of one exam. It does not protect against somebody who wants to cheat.
- Mail is the way in for most people. Whoever reads the mailbox can sign in. Passkeys, or single sign-on for a team, close this gap.
- The house runs on one server with one database. That is simple to understand and to restore. It is not made to survive the loss of a data centre without a pause.
- Nobody outside the project has tested the house yet.

## Reporting a weakness

Write to the address in `https://securi.foo/.well-known/security.txt`. Tell us what you did, what you saw and how we can repeat it. Please give us time to fix it before you publish.

You may test with accounts of your own. Do not read or change the data of others, do not slow the service down, and stop as soon as you have shown the problem.

For the material of versions 1 to 3, see [SECURITY.md](../../SECURITY.md) in the main folder.
