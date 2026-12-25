# Before the opening night

What only the owner can decide or do. `securifu check` watches over most of it and says what is still open.

## Decide

- [ ] **Who may see the code.** This repository is public. The paid features are in it for everybody to read. Move `securi-fu/` to a private repository, or choose a licence that fits a commercial product. Whatever was public once may have been copied.
- [ ] **What people may do with what they take home:** the lessons, the guards in `securifu.pyz`, the skills and the plugin. The terms have a gap for it. A plugin directory also asks for a licence in the plugin itself.
- [ ] **The name.** Have “Securi Fu” checked against registered trade marks before you print or advertise it. There are older names in security that sound close to it.
- [ ] **The prices** in `company/plans.json`, and whether they include VAT.
- [ ] **What you promise people who report a weakness.** Many companies say that they take no legal steps against testers who keep to the rules. It brings better reports, and it is your promise to make.
- [ ] **What a refund looks like** and from when a subscription can be cancelled. The terms have a gap for it.

## Fill in

- [ ] Company number, registered office, contact address and VAT number of Securitystack Ltd in `company/plans.json`. The law asks for them on the website.
- [ ] The gaps in `company/legal/privacy.md` and `company/legal/terms.md`: they are drafts and need a lawyer. Remove the line that says so when it is done.
- [ ] Whether the company has to register with the Information Commissioner’s Office and pay its fee.
- [ ] Contracts with the providers that see personal data: server, mail, payment, and the author model if you use it.

## Set up

- [ ] The server, the names and the first start: [running the house](operating.md#the-first-start).
- [ ] What your provider does against a flood of traffic. The house copes with slow and noisy visitors, but it is one server.
- [ ] Mail with SPF, DKIM and DMARC.
- [ ] Stripe, first with test keys: one purchase, one change of chairs, one failed card, one cancellation.
- [ ] A place for daily copies outside the server, and one restore as a rehearsal.
- [ ] The signing keys in a safe place, and a second person who can reach them.
- [ ] A second place for the digests of `securifu.pyz` and of the plugin, for example the release page of the repository. A digest from the same server as the file proves little.

## Look at with your own eyes

- [ ] Each of the 35 lessons. They were written with care and checked by rules, but the sources and the wording need the eye of a person who answers for them.
- [ ] The compliance map in `company/crosswalk.json`, with somebody who knows the laws and standards that your customers care about. Nine entries were compared with the texts on 25 December 2026. PCI DSS, ISO and SOC 2 have `basis: summary`: they were written from public summaries, and the page says so. Compare them with your copy, correct them, and then set `basis` to `text`.
- [ ] The headlines after the first daily round. All eight feeds were read on 25 December 2026, and 19 of the 35 teachers found something that day.
- [ ] One full exam as a person, and one with an agent of your own.

## Then

- [ ] Ask three teams to use it for a month before you sell it widely.
- [ ] Agree who reads what waits backstage, and how fast. A teacher that nobody answers stops growing.
- [ ] Have the house tested by somebody who did not build it. The rules for that are in [security of the house](security.md).
