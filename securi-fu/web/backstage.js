"use strict";
/* Securi Fu · backstage: where the owners of the academy answer the teachers. */
{
  const { $, h, api, day, list } = window.House, { complain, form, press, field, section, plural } = window.Desk, root = $("#backstage");
  const data = JSON.parse(root.dataset.house), faculty = Object.fromEntries(data.teachers.map((item) => [item.id, item]));
  const name = (id) => faculty[id]?.name || id, prop = (id, size = 48) => h("img", { class: "face", src: faculty[id]?.prop || data.chair, alt: "", width: String(size), height: String(size), loading: "lazy" });
  const HIDDEN = /(?!\n)[\p{C}\p{Zl}\p{Zp}\u034f\u115f\u1160\u17b4\u17b5\u2800\u3164\ufe00-\ufe0f\uffa0\u{e0100}-\u{e01ef}]/gu;
  const LEVELS = [["Asks first", "Every change waits for you."], ["Headlines", "News from the approved sources and the figures about missed records go out alone."], ["Scenes too", "Also the names and the pressure in a scene, after the examiner has agreed."]];
  const STATES = { published: "Published", rejected: "Refused", failed: "Did not pass the checks", stale: "Out of date" };
  const FROM = { "the file": "New words in the file of this teacher", "another academy": data.feeds.other };
  const before = h("div", {}, section("Before you open", h("p", { class: "meta" }, "The house looks at its files, its mail and its prices. This takes a moment.")));
  let stage = null, news = "";

  const step = (path, body) => api(`/api/v1/backstage/${path}`, body);
  /** A value from a lesson as plain lines. A character that nobody would see shows its number. */
  function say(value) {
    if (value === null || value === undefined || (Array.isArray(value) && !value.length)) return "Nothing";
    if (Array.isArray(value)) return value.map(say).join(value.some((item) => typeof item === "object") ? "\n\n" : "\n");
    return typeof value === "object" ? Object.entries(value).map(([key, item]) => `${key}: ${typeof item === "object" ? `\n${say(item)}` : item}`).join("\n") : String(value).replace(HIDDEN, (sign) => `[U+${sign.codePointAt(0).toString(16).toUpperCase().padStart(4, "0")}]`);
  }
  const teachers = (label = "Choose") => [h("option", { value: "" }, label), data.teachers.map((item) => h("option", { value: item.id }, `${item.title}, with ${item.name}`))];

  async function open(text = "") {
    stage = await api("/api/v1/backstage");
    news = text;
    draw();
    if (text) scrollTo(0, 0);
  }

  /** What is still missing before the house may open. It takes the house some seconds to find out, so it comes after the rest. */
  async function check() {
    try {
      const { launch } = await api("/api/v1/backstage/check"), stops = launch.filter((item) => item.level === "stop"), looks = launch.filter((item) => item.level !== "stop");
      before.replaceChildren(...(launch.length ? [section("Before you open", h("ul", { class: "keys" }, [...stops, ...looks].map((item) => h("li", {}, h("span", {}, item.text), h("small", { class: item.level === "stop" ? "bad" : null }, item.level === "stop" ? "Needed" : "Have a look")))))] : []));
    } catch (problem) { before.replaceChildren(section("Before you open", h("p", {}, problem.message))); }
  }

  function proposal(item) {
    const reason = h("input", { maxlength: "300", autocomplete: "off" });
    const answer = (yes) => async () => {
      await step("decide", { proposal: item.id, yes, reason: reason.value });
      await open(yes ? `${item.name} has a new edition.` : `${item.name} has your answer.`);
    };
    return h("li", {}, h("div", { class: "row-of" }, prop(item.teacher, 56), h("div", {}, h("h3", {}, item.name), h("p", { class: "meta" }, `${FROM[item.author] || `Written by ${item.author}`}, ${day(item.created)}`))),
      h("p", {}, item.why), item.sources.length ? h("div", { class: "meta" }, "Based on:", h("ul", {}, item.sources.map(({ url, title }) => h("li", {}, h("a", { href: url, rel: "noopener noreferrer", target: "_blank" }, title))))) : null,
      item.parts.map((part) => h("div", {}, h("p", { class: "meta" }, part.path.replaceAll(".", ", ").replaceAll("_", " ")), h("div", { class: "change" }, h("pre", { "aria-label": "Before" }, say(part.old)), h("pre", { "aria-label": "After" }, say(part.new))))),
      item.examiner ? h("p", { class: "note" }, h("b", {}, item.examiner.ok ? "The examiner agrees. " : "The examiner has doubts. "), item.examiner.why || list(item.examiner.problems || [])) : null,
      h("label", {}, h("span", {}, "Your reason"), reason, h("small", {}, "It goes into the record, and a refused teacher repeats it in the diary.")),
      h("p", { class: "row-of" }, press("Publish this edition", answer(true), ""), press("Refuse", answer(false))));
  }

  /** New teachers in a short list: what they train, why and for whom. All words are one click away, and one yes seats everybody who is ticked. */
  function newcomers(found) {
    const items = found.sort((a, b) => a.place - b.place), ticks = new Map(items.map((item) => [item.id, h("input", { type: "checkbox", checked: true, "aria-label": item.name })])), label = () => { const count = [...ticks.values()].filter((box) => box.checked).length; for (const button of buttons) button.textContent = count ? `Give ${count === 1 ? "this teacher" : `these ${count} teachers`} a chair` : "Choose somebody"; };
    const seat = async () => {
      const chosen = items.filter((item) => ticks.get(item.id).checked).map((item) => item.id);
      if (!chosen.length) throw new Error("Choose at least one teacher.");
      const { seated, trouble } = await step("seat", { proposals: chosen });
      sessionStorage.setItem("securi-fu:news", `${plural(seated.length, "new teacher has", "new teachers have")} a chair.${trouble.length ? ` ${trouble.join(" ")}` : ""}`);
      location.reload();
    }, buttons = [press("-", seat, ""), press("-", seat, "")];
    const kinds = [...new Set(items.map((item) => item.type))];
    const rows = kinds.map((kind) => h("div", { class: "newkind" }, h("h3", {}, kind), h("ul", { class: "newcomers" }, items.filter((item) => item.type === kind).map((item) => h("li", {}, h("label", {}, ticks.get(item.id), h("img", { class: "face", src: item.picture, alt: "", width: "56", height: "56", loading: "lazy" }), h("span", {}, h("b", {}, item.subject), h("small", {}, `with ${item.name}, ${item.mins} minutes`))),
      h("p", {}, h("b", {}, "You learn to "), `${item.goal[0].toLowerCase()}${item.goal.slice(1)}`), h("p", {}, h("b", {}, "Why? "), item.says), h("p", {}, h("b", {}, "For whom? "), `${item.whom.replace(/\.$/, "")}.`),
      h("details", {}, h("summary", {}, "Read every word"), item.parts.map((part) => h("div", {}, h("p", { class: "meta" }, part.path.replaceAll(".", ", ").replaceAll("_", " ")), h("pre", {}, say(part.new)))), h("p", { class: "row-of" }, press("Refuse this one", async () => { await step("decide", { proposal: item.id, yes: false, reason: "" }); await open(`${item.name} has your answer.`); }))))))));
    for (const box of ticks.values()) box.addEventListener("change", label);
    label();
    return section(items.length === 1 ? "A new teacher asks for a chair" : `${items.length} new teachers ask for a chair`, h("p", {}, "Visitors do not see them yet. When you say yes, each lesson is signed and goes into the prompt book, and the teacher takes a seat."), h("p", { class: "row-of last" }, buttons[0]), rows, h("p", { class: "row-of last" }, buttons[1]));
  }

  function draw() {
    const fresh = stage.proposals.filter((item) => item.state === "waiting" && item.kind === "new"), waiting = stage.proposals.filter((item) => item.state === "waiting" && item.kind !== "new"), past = stage.proposals.filter((item) => item.state !== "waiting").slice(0, 15), { count, club } = stage;
    root.replaceChildren(...[
      h("header", { class: "house-head" }, h("div", {}, h("h1", {}, "Backstage"), h("p", { class: "meta" }, `${plural(count.people, "person", "people")}, ${plural(count.agents, "agent", "agents")}, ${plural(count.plays, "finished scene", "finished scenes")}, ${plural(count.credentials, "certificate", "certificates")}`)),
        h("div", { class: "row-of" }, h("a", { class: "btn quiet", href: "/app" }, "My house"), press("Read the news now", async () => {
          const { report } = await step("tick", {});
          await open(`The round is over. ${plural(report.published.length, "teacher has", "teachers have")} published, ${plural(report.waiting.length, "waits", "wait")} for you.`);
        }))),
      h("div", { class: "said", role: "status" }, news ? h("p", {}, news) : null),
      fresh.length ? newcomers(fresh) : null,
      section(waiting.length ? "The teachers ask you" : fresh.length ? "Changes of a lesson" : "Nobody is waiting", waiting.length ? h("ul", { class: "queue" }, waiting.map(proposal)) : h("p", {}, "When a teacher wants to change a lesson, the old and the new words appear here."),
        h("p", { class: "meta" }, stage.tick ? `The last round was on ${day(stage.tick)}. ` : "There was no round yet. ", stage.author ? "The author model is on." : "The author model is off. Teachers bring headlines and figures, and people write the lessons.", stage.waiting ? ` ${plural(stage.waiting, "person waits", "people wait")} for the mail that the plans are open.` : "")),
      before,
      section("What a teacher may do alone", h("p", {}, "Questions, rules, sources and the compliance map always need you."), h("ul", { class: "keys" }, LEVELS.map(([label, text]) => h("li", {}, h("span", {}, h("b", {}, label), h("small", {}, text))))),
        h("div", { class: "levels" }, data.teachers.map((item) => h("label", {}, h("span", {}, item.name), h("select", { onchange: async (event) => {
          const box = event.target, before = String(stage.levels[item.id]);
          try { await step("level", { teacher: item.id, level: Number(box.value) }); stage.levels[item.id] = Number(box.value); } catch (problem) { const note = h("p"); box.value = before; $(".said", root).replaceChildren(note); complain(note, problem); scrollTo(0, 0); }
        } }, LEVELS.map(([label], level) => h("option", { value: String(level), selected: stage.levels[item.id] === level }, label))))))),
      stage.wanted.length ? section("Seats that people ask for", h("p", {}, "Weaknesses in the reports of your customers that no teacher covers."), h("ul", { class: "keys" }, stage.wanted.map((item) => h("li", {}, h("span", {}, item.cwe), h("small", {}, `${plural(item.hits, "finding", "findings")} in ${plural(item.orgs, "house", "houses")}`))))) : null,
      stage.houses.length ? section("Houses with a plan", h("div", { class: "scroll", tabindex: "0", role: "region", "aria-label": "Houses with a plan" }, h("table", { class: "list" }, h("thead", {}, h("tr", {}, ["House", "Plan", "Chairs", "Until", "Number"].map((text) => h("th", { scope: "col" }, text)))),
        h("tbody", {}, stage.houses.map((item) => h("tr", {}, h("td", {}, item.name), h("td", {}, item.plan), h("td", {}, `${item.used} of ${item.chairs + item.staff}`), h("td", {}, item.paid_until ? day(item.paid_until) : "No end"), h("td", {}, h("code", {}, item.id)))))))) : null,
      h("div", { class: "columns" },
        section("Set a plan", h("p", {}, "For customers who pay by invoice. The number of the house stands in its settings."), form([field("Number of the house", h("input", { name: "org", required: true, autocomplete: "off", placeholder: "org_" })), field("Plan", h("select", { name: "plan" }, data.plans.map((item) => h("option", { value: item.id }, item.name)))),
          h("div", { class: "pair" }, field("Full chairs", h("input", { type: "number", name: "people", min: "1", max: "100000", value: "20", required: true })), field("Staff chairs", h("input", { type: "number", name: "staff", min: "0", max: "100000", value: "80", required: true }))), field("Until", h("input", { type: "date", name: "until", required: true }))], "Set the plan", async (doc) => { await step("plan", { ...doc, people: Number(doc.people), staff: Number(doc.staff) }); await open("The plan is set."); }, "quiet")),
        club ? section(`Members of ${club.name}`, h("p", {}, `They get the Individual licence for free. An address of ${club.name} does it by itself. For everybody else there is one code, which ${club.name} can hand to its members.`), h("p", { class: "meta" }, `${plural(club.members, "member has", "members have")} the licence.${club.made ? ` The code was made on ${day(club.made)}, counts until ${day(club.until)}, and was used ${plural(club.used, "time", "times")}.` : " There is no code yet."}`),
          press(club.made ? "Make a new code, the old one ends" : "Make a code", async () => { const { code } = await step("code", {}); await open(`The code for members is ${code}. You see it only now, so copy it.`); })) : null,
        section("Withdraw an edition", h("p", {}, "The last edition before it comes back. Certificates from the withdrawn ones stop counting, and we write to the people behind them. From then on the teacher asks before every change."), form([field("Teacher", h("select", { name: "teacher", required: true, onchange: (event) => { event.target.form.elements.edition.value = faculty[event.target.value]?.edition || ""; } }, teachers())),
          field("First edition that has to go", h("input", { type: "number", name: "edition", min: "2", required: true }), "Everything from this edition on is withdrawn. The page of the teacher lists them all."), field("Reason", h("input", { name: "reason", required: true, maxlength: "200", autocomplete: "off" }), "Public, in the prompt book.")], "Withdraw the edition", async (doc) => {
          const { credentials } = await step("rollback", { ...doc, edition: Number(doc.edition) });
          await open(`${name(doc.teacher)} is back on the earlier edition. ${plural(credentials, "certificate has", "certificates have")} stopped counting.`);
        }, "danger")),
        section("Withdraw a certificate", form([field("Number", h("input", { name: "credential", required: true, autocomplete: "off" })), field("Reason", h("input", { name: "reason", required: true, maxlength: "200", autocomplete: "off" }))], "Withdraw the certificate", async (doc) => { await step("withdraw", doc); await open("The certificate is withdrawn."); }, "danger"))),
      past.length ? section("Answered lately", h("ul", { class: "keys" }, past.map((item) => h("li", {}, h("span", {}, h("b", {}, `${item.name}: ${STATES[item.state]}`), h("small", {}, item.why), item.checks?.length ? h("small", {}, `The checks say: ${item.checks.slice(0, 3).join(", ")}`) : null, item.reason ? h("small", {}, `The reason: ${item.reason}`) : null), h("small", {}, day(item.decided || item.created)))))) : null,
      section("What the teachers read", h("ul", { class: "keys" }, Object.entries(data.feeds).map(([id, title]) => {
        const feed = stage.feeds.find((item) => item.id === id);
        return h("li", {}, h("span", {}, h("b", {}, title), feed ? h("small", { class: feed.error ? "bad" : null }, feed.error || (id === "other" ? plural(feed.found, "offer", "offers") : plural(feed.found, "article", "articles"))) : null), h("small", {}, feed?.checked ? day(feed.checked) : "Not read yet"));
      })),
        stage.news.length ? h("details", { class: "manage" }, h("summary", {}, "The last articles"), h("ul", { class: "keys" }, stage.news.map((item) => h("li", {}, h("span", {}, h("a", { href: item.url, rel: "noopener noreferrer", target: "_blank" }, item.title), h("small", {}, `${data.feeds[item.source] || item.source}, ${day(item.published)}${item.note ? ` · ${item.note}` : ""}`)), h("small", {}, list(item.teachers.slice(0, 3).map((entry) => name(Array.isArray(entry) ? entry[0] : entry))) || "Nobody"))))) : null),
    ].filter(Boolean));
  }

  const said = sessionStorage.getItem("securi-fu:news") || "";
  sessionStorage.removeItem("securi-fu:news");
  open(said).then(check).catch((problem) => root.replaceChildren(h("h1", {}, "Backstage"), h("p", {}, problem.message), h("p", {}, h("a", { class: "btn", href: "/app" }, "My house"))));
}
