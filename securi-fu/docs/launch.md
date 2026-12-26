# Before the opening night

What only the owner can decide or do. `securifu check` watches over most of it and says what is still open.

## Decide

- [ ] **Who may see the code.** This repository is public. The paid features are in it for everybody to read. Move `securi-fu/` to a private repository, or choose a licence that fits a commercial product. Whatever was public once may have been copied.
- [ ] **What people may do with what they take home:** the lessons, the guards in `securifu.pyz`, the skills and the plugin. The terms have a gap for it. A plugin directory also asks for a licence in the plugin itself.
- [ ] **The name.** Have “Securi Fu” checked against registered trade marks before you print or advertise it. There are older names in security that sound close to it.
- [ ] **The prices** in `company/plans.json`, and whether they include VAT. They are a proposal: a full chair for people who build, run or decide about software, a staff chair with the six teachers for everyone, and one amount for Enterprise.
- [ ] **What you promise people who report a weakness.** Many companies say that they take no legal steps against testers who keep to the rules. It brings better reports, and it is your promise to make.
- [ ] **OWASP.** The website says that Community is offered through OWASP and that members of OWASP get the Individual licence for free. The brand rules of OWASP ask for an arrangement with the OWASP Foundation, and they forbid anything that looks as if the Foundation recommends a product. Get this arrangement in writing. Then set `agreed` to `true` under `members` in `company/plans.json`. `check` reminds you.
- [ ] **What a refund looks like** and from when a subscription can be cancelled. The terms have a gap for it.

## Fill in

- [ ] Who sells: a company, or a person in their own name. Fill in name, address and contact address under `seller` in `company/plans.json`, and for a company its number as well. The law asks for them on the website. Until then the pages point to `/about`.
- [ ] The gaps in `company/legal/privacy.md` and `company/legal/terms.md`: they are drafts and need a lawyer. Remove the line that says so when it is done.
- [ ] Whether the company has to register with the Information Commissioner’s Office and pay its fee.
- [ ] Contracts with the providers that see personal data: server, mail, payment, and the author model if you use it.

## Set up

- [ ] The server, the names and the first start: [running the house](operating.md#the-first-start).
- [ ] What your provider does against a flood of traffic. The house copes with slow and noisy visitors, but it is one server.
- [ ] Mail with SPF, DKIM and DMARC.
- [ ] Stripe, first with test keys: one purchase with both kinds of chairs, one with Google Pay, one change of chairs, one failed card, one cancellation.
- [ ] The apps at Google and LinkedIn for the sign-in, with the rules of both for their buttons.
- [ ] A place for daily copies outside the server, and one restore as a rehearsal.
- [ ] The signing keys in a safe place, and a second person who can reach them.
- [ ] A second place for the digests of `securifu.pyz` and of the plugin, for example the release page of the repository. A digest from the same server as the file proves little.

## Look at with your own eyes

- [ ] Each of the 54 lessons. They were written with care and checked by rules, but the sources and the wording need the eye of a person who answers for them.
- [ ] What the teachers say in a talk. Each of them has 13 answers or more of its own under `asked`. Read them on the page of the teacher under “What people ask”.
- [ ] The comparison with other kinds of training in `company/compare.json`. It names no provider, and `company check` refuses their names. It rests on the public pages of four of them on the day in `checked`. Keep your notes about these pages, because whoever compares has to be able to prove it. Prices change, so look again before you open and every three months after that. `check` reminds you.
- [ ] The figures from Gartner and MIT in `company/place.json`. Those with `opened: false` come from press releases that nobody has opened from here. Ask Gartner whether you may quote them on a page that sells something.
- [ ] The compliance map in `company/crosswalk.json`, with somebody who knows the laws and standards that your customers care about. Ten entries were compared with the texts on 25 December 2026. PCI DSS, ISO and SOC 2 have `basis: summary`: they were written from public summaries, and the page says so. Compare them with your copy, correct them, and then set `basis` to `text`.
- [ ] The headlines after the first daily round. All eight feeds were read on 25 December 2026, and 19 of the 35 teachers found something that day.
- [ ] The register of programming languages in `securifu/guards/tongues.py`. It was checked on 26 December 2026. Young languages change within months, so look again every three months and write the day into `CHECKED`.
- [ ] The code in the questions of the language teachers, with somebody who writes that language every day.
- [ ] One full exam as a person, and one with an agent of your own.

## Then

- [ ] Ask three teams to use it for a month before you sell it widely.
- [ ] Agree who reads what waits backstage, and how fast. A teacher that nobody answers stops growing.
- [ ] Have the house tested by somebody who did not build it. The rules for that are in [security of the house](security.md).
