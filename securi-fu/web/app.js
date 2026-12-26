"use strict";
/* Securi Fu · the signed-in area: seats, agents, team, findings, evidence and settings. */
{
  const { $, $$, h, api, memory, list, day, SAID, card, enliven } = window.House, { old, form, press, sure, field, section, code, plural } = window.Desk;
  const LIGHTS = ["not met yet", "met more than 30 days ago", "met in the last 30 days", "certified"];

  // ---- signing in

  const toBytes = (text) => Uint8Array.from(atob(text.replace(/-/g, "+").replace(/_/g, "/")), (letter) => letter.charCodeAt(0));
  const toText = (buffer) => btoa(String.fromCharCode(...new Uint8Array(buffer))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");

  /** Talk to the device about a passkey. A person who closes the dialog gets a calm sentence. */
  async function device(kind, options) {
    let made;
    try {
      made = await navigator.credentials[kind]({ publicKey: options });
    } catch (problem) {
      throw new Error(problem.name === "InvalidStateError" ? "This device already has a passkey for you." : "The passkey was not used.");
    }
    return { id: made.id, response: Object.fromEntries(["clientDataJSON", "attestationObject", "authenticatorData", "signature"].filter((key) => made.response[key]).map((key) => [key, toText(made.response[key])])) };
  }

  async function passkeyEnter() {
    const ask = await api("/api/v1/passkeys/ask", {});
    await api("/api/v1/passkeys/enter", await device("get", { ...ask, challenge: toBytes(ask.challenge) }));
  }

  async function passkeyNew(name) {
    const ask = await api("/api/v1/passkeys/new", {});
    const made = await device("create", { ...ask, challenge: toBytes(ask.challenge), user: { ...ask.user, id: toBytes(ask.user.id) }, excludeCredentials: ask.excludeCredentials.map((item) => ({ ...item, id: toBytes(item.id) })) });
    await api("/api/v1/passkeys/save", { ...made, name });
  }

  /** The page where somebody was before signing in. It is asked for once. */
  function before() {
    const next = memory.read("next", null);
    memory.write("next", null);
    return /^\/[a-z]/.test(next || "") ? next : null;
  }

  function onward() {
    location.assign(before() || "/app");
  }

  const door = $("[data-enter]");
  if (door) {
    const button = $("button", door), status = $("[role=status]", door), token = location.hash.slice(1);
    history.replaceState(null, "", location.pathname);
    if (token) button.hidden = false; else status.replaceChildren("This page needs the link from your mail. ", h("a", { href: "/app" }, "Ask for a new one"));
    button.addEventListener("click", async () => {
      button.disabled = true;
      try { await api("/api/v1/enter", { token }); onward(); } catch (problem) { button.hidden = true; status.replaceChildren(problem.message, " ", h("a", { href: "/app" }, "Ask for a new one")); }
    });
  }

  const root = $("#app");
  if (root) {
    const data = JSON.parse(root.dataset.house), faculty = Object.fromEntries(data.teachers.map((item) => [item.id, item]));
    const who = (id) => faculty[id] || { id, name: id, title: "not on stage today", prop: data.seat };
    const plans = Object.fromEntries(data.plans.map((item) => [item.id, item]));
    let me = null, house = null, news = "", preset = null, shownKey = null;

    // ---- small parts

    const prop = (name, size = 44) => h("img", { class: "face", src: who(name).prop, alt: "", width: String(size), height: String(size), loading: "lazy" });
    const lead = () => ["owner", "manager"].includes(house.role);
    const step = (path, body) => api(`/api/v1/orgs/${house.org.id}/${path}`, body);
    const chairOf = (id) => house.chairs.find((item) => item.id === id);
    const vacant = !data.teachers.some((item) => item.seat === "F6");
    function mini(lights) {
      const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg"), count = Object.values(lights).filter((level) => level > 1).length;
      const order = [...data.teachers.map((item) => item.id), ...(vacant ? [""] : [])], wide = Math.ceil(order.length / 6);
      svg.setAttribute("viewBox", `0 0 ${wide * 9 - 2} 52`); svg.setAttribute("class", "mini"); svg.setAttribute("role", "img"); svg.setAttribute("aria-label", `${count} of ${data.teachers.length} seats are lit`);
      for (const [n, id] of order.entries()) {
        const rect = document.createElementNS(ns, "rect");
        rect.setAttribute("x", n % wide * 9); rect.setAttribute("y", Math.floor(n / wide) * 9);
        rect.setAttribute("width", 7); rect.setAttribute("height", 7); rect.setAttribute("rx", 1.6);
        if (lights[id]) rect.setAttribute("class", `l${lights[id]}`);
        svg.append(rect);
      }
      return svg;
    }

    /** What to teach: a route, the lessons of one rule, or a single teacher. */
    function lessons(selected) {
      const option = (value, text) => h("option", { value, selected: value === selected }, text);
      return h("select", { name: "what", required: true }, h("option", { value: "" }, "Choose"),
        h("optgroup", { label: "Routes" }, data.routes.map((item) => option(`route:${item.id}`, `${item.name}, ${item.teachers.length} lessons`))),
        house.map ? h("optgroup", { label: "Rules" }, house.map.flatMap((item) => [option(`rule:${item.rule}`, `${item.name}, ${item.clause}: ${plural(item.lessons.length, "lesson", "lessons")}`), ...(item.more ? [option(`more:${item.rule}`, `${item.name}, ${item.clause}: ${plural(item.more.teachers.length, "lesson", "lessons")} for ${item.more.who[0].toLowerCase()}${item.more.who.slice(1)}`)] : [])])) : null,
        data.types.map((type) => h("optgroup", { label: type.name }, data.teachers.filter((item) => item.type === type.id).map((item) => option(`teacher:${item.id}`, `${item.title}, with ${item.name}`)))));
    }

    function chosen(value) {
      const [kind, id] = value.split(":");
      return kind === "route" ? data.routes.find((item) => item.id === id).teachers : kind === "rule" ? house.map.find((item) => item.rule === id).lessons : kind === "more" ? house.map.find((item) => item.rule === id).more.teachers : [id];
    }

    // ---- my seats

    function seats() {
      const mine = house.me;
      if (!mine) return section("No chair yet", h("p", {}, "You belong to this organisation, but all its chairs are taken. Ask an owner for one."));
      const chair = chairOf(mine.chair), place = memory.read("place", null), exams = house.limits.exams, lit = Object.values(mine.lights).filter((level) => level > 1).length;
      const sits = (item) => h("li", {}, h("a", { class: "seat", href: `/faculty/${item.id}`, "data-light": mine.lights[item.id] ? String(mine.lights[item.id]) : null }, prop(item.id, 72), h("span", {}, item.title, h("i", {}, `with ${item.name}`), h("i", { class: "hide" }, `, ${LIGHTS[mine.lights[item.id] || 0]}`))));
      const row = (name, items, more = null) => items.length || more ? h("li", { class: "row" }, h("p", {}, h("b", {}, name)), h("ul", {}, items.map(sits), more)) : null;
      const yours = vacant ? row("Your own", [], h("li", {}, h("a", { class: "seat last", href: "/empty-chair" }, h("img", { class: "face", src: data.seat, alt: "", width: "72", height: "72" }), h("span", {}, "Your seat", h("i", {}, "a teacher from your last incident"))))) : null;
      const kinds = (items) => data.types.map((type) => row(type.name, items.filter((item) => item.type === type.id))), light = Boolean(chair?.staff && exams), covered = data.teachers.filter((item) => item.seat[0] === "A"), others = data.teachers.filter((item) => item.seat[0] !== "A");
      const rows = light ? [row("With your staff chair", covered)] : [...kinds(data.teachers), yours];  // A staff chair shows first what it covers.
      const rest = light ? h("details", { class: "manage" }, h("summary", {}, `Talk to ${others.length} more teachers. Their training is free, without an exam`), h("ol", {}, kinds(others))) : null;
      const route = data.routes[0].teachers.concat(data.teachers.map((item) => item.id)), next = route.find((id) => (mine.lights[id] || 0) < 2);
      const month = new Date(Date.now() - 30 * 864e5).toISOString().slice(0, 10);
      const ready = (task) => task.needs !== "training" && Boolean(task.trained) && (task.trained.slice(0, 10) >= task.opens || task.trained.slice(0, 10) >= month);  // First the talk, then the exam. A talk from last year does not count for this one.
      const tasks = mine.tasks.map((task) => {
        const talked = ready(task), exam = task.needs !== "training";
        return line(task.teacher, `/faculty/${task.teacher}#${exam && talked ? "exam" : "talk"}`, `${exam ? (talked ? "Talk done, the exam is left" : "A talk, then the exam") : "A talk"} · ${task.late ? "late since" : "due on"} ${day(task.due)}${task.reason ? ` · ${task.reason}` : ""}`, task.late);
      });
      const changed = mine.changed.map((item) => line(item.teacher, `/faculty/${item.teacher}#exam`, `New edition since your exam: ${item.notes.at(-1)}`));
      const first = mine.tasks[0], greeter = first ? first.teacher : next;
      return [h("div", { class: "hall" },
        h("div", {}, greeter ? greeting(who(greeter), first && ready(first), first ? `${first.late ? "Late since" : "Due on"} ${day(first.due)}` : "", lit) : null, h("nav", { class: "plan", "aria-label": "Your seats" }, h("ol", {}, rows), rest),
          h("ul", { class: "legend" }, h("li", { class: "l1" }, "Trained more than 30 days ago"), h("li", { class: "l2" }, "Trained in the last 30 days"), exams ? h("li", { class: "l3" }, "Certified") : null)),
        h("aside", { class: "next" }, h("h2", {}, tasks.length ? "To do" : "What is next"), h("ul", { class: "lines" }, tasks.slice(0, 6), changed.slice(0, 3),
          !tasks.length && next ? line(next, `/faculty/${next}#talk`, lit ? "The next one to talk to" : "A good place to begin") : null,
          line(me.today.teacher, "/bell#tonight", `Today, one minute: ${me.today.cue}`),
          h("li", {}, h("a", { href: "/your-place" }, h("img", { class: "face", src: data.seat, alt: "", width: "44", height: "44" }), h("span", {}, h("b", {}, data.parts[place] ? `Your part: ${data.parts[place].toLowerCase()}` : "Your place next to AI"), h("small", {}, data.parts[place] ? "See how it grows until 2030" : "Five minutes that show where you contribute most"))))), tasks.length > 6 ? h("details", { class: "manage" }, h("summary", {}, `${tasks.length - 6} more to do`), h("ul", { class: "lines" }, tasks.slice(6))) : null, exams ? null : h("p", { class: "meta" }, "Talks and practice are free and fill your seats. Exams with certificates are part of a paid plan. ", h("a", { href: "#plan" }, "See your plan")))),
      exams ? section("Your certificates", chair?.credentials.length ? h("ul", { class: "papers" }, chair.credentials.map(paper)) : h("p", {}, "None yet. Pass an exam, and its certificate appears here.")) : null];
    }

    /** The teacher who comes next, in person. */
    function greeting(teacher, exam, due, lit) {
      const words = h("div", {}, h("h2", {}, exam ? `One thing is left with ${teacher.name}: the exam` : due ? `${teacher.name} is waiting for you` : lit ? `${teacher.name} could be next` : `Begin with ${teacher.name}`),
        h("p", {}, exam ? "Six requests without hints. Then your certificate is ready." : `${teacher.title}, about ${teacher.mins} minutes.`, due ? h("small", {}, due) : null),
        h("p", { class: "acts" }, h("a", { class: "btn big", href: `/faculty/${teacher.id}#${exam ? "exam" : "talk"}` }, exam ? "Go to the exam" : `Talk to ${teacher.name}`)));
      const spot = h("div", { class: "spot" }), box = h("section", { class: "waiting" }, words, spot);
      card(teacher.id).then((node) => { const figure = $(".figure", node), cue = $(".cue", node); if (figure) spot.replaceChildren(figure); if (cue) words.prepend(h("p", { class: "word" }, cue.textContent)); enliven(box); }).catch(() => null);
      return box;
    }

    const line = (teacher, href, text, late) => h("li", {}, h("a", { href }, prop(teacher), h("span", {}, h("b", {}, who(teacher).name), h("small", { class: late ? "bad" : null }, text))));

    function paper(item) {
      const good = item.state === "valid";
      const words = { expired: "Expired", withdrawn: "Withdrawn", "withdrawn edition": "Lesson withdrawn", stale: "The agent has changed", "chair left": "Retired" };
      return h("li", {}, h("a", { class: `paper slip${good ? "" : " old"}`, href: `/c/${item.id}` }, prop(item.teacher, 56), h("span", {}, h("b", {}, who(item.teacher).name), h("small", {}, good ? `Until ${day(item.until)}` : words[item.state] || item.state))));
    }

    // ---- agents

    function agents() {
      const rows = house.chairs.filter((item) => item.kind === "agent"), keepers = house.chairs.filter((item) => item.kind === "person");
      const out = [h("p", { class: "lead" }, "An agent sits the same exams as you. Its licence counts only for the exact build that passed.")];
      if (shownKey) out.push(keyCard());
      if (house.calls.length) out.push(section("Call it", h("p", {}, "These agents have finished an exam. Before you see the result, say what you expect. It shows how well you know your agent."),
        h("ul", { class: "lines wide" }, house.calls.map((item) => h("li", {}, h("a", { href: `#call-${item.id}` }, prop(item.teacher), h("span", {}, h("b", {}, `${item.name} with ${who(item.teacher).name}`), h("small", {}, `Exam on ${day(item.finished)}`))))))));
      out.push(section(rows.length ? "Your agents" : null, rows.map((item) => h("article", { class: "agent" }, mini(item.lights), h("div", {}, h("h3", {}, item.name), item.about ? h("p", {}, item.about) : null,
        h("p", { class: "meta" }, `Keeper: ${item.keeper_name || "nobody"} · ${item.build ? `build ${item.build.slice(7, 19)}` : "no build card yet"} · ${item.last ? `last played on ${day(item.last)}` : "has not played yet"}`),
        item.credentials.length ? h("ul", { class: "papers" }, item.credentials.slice(0, 12).map(paper)) : null,
        h("details", { class: "manage" }, h("summary", {}, "Manage"), h("div", { class: "drawer" },
          item.keys.length ? h("ul", { class: "keys" }, item.keys.map((key) => h("li", {}, h("span", {}, h("b", {}, key.name), h("small", {}, `${key.used ? `used on ${day(key.used)}` : "not used yet"}, ends on ${day(key.expires)}`)), sure("Withdraw", "The agent stops at once.", "Withdraw the key", async () => { await step("keys/drop", { key: key.id }); await reload("The key is withdrawn."); })))) : h("p", {}, "This agent has no key."),
          h("p", { class: "row-of" }, press("New key", async () => { shownKey = { name: item.name, key: (await step("agents/key", { chair: item.id })).key }; await reload("A new key is ready."); }),
            sure("Give the chair back", `${item.name} loses its keys and licences.`, "Yes, give it back", async () => { await step("agents/release", { chair: item.id }); await reload(`${item.name} has left.`); })),
          lead() && keepers.length > 1 ? form([field("Keeper", h("select", { name: "keeper" }, keepers.map((person) => h("option", { value: person.person, selected: person.person === item.keeper }, person.name))))], "Hand over", async (doc) => { const { changed } = await step("agents/keeper", { chair: item.id, keeper: doc.keeper }); await reload(changed ? `${item.name} has a new keeper. Its old keys have stopped, and the new keeper can make a new one.` : `${item.keeper_name} already keeps ${item.name}.`); }, "quiet") : null)))))));
      const places = house.agents, free = places.room - places.used;
      out.push(section("Give an agent a chair", free > 0 ? form([field("Name", h("input", { name: "name", required: true, maxlength: "60", autocomplete: "off" })), field("What it does", h("input", { name: "about", maxlength: "300", autocomplete: "off" }), "One sentence, so that a colleague understands it."),
        lead() && keepers.length > 1 ? field("Keeper", h("select", { name: "keeper" }, keepers.map((person) => h("option", { value: person.person, selected: person.person === me.id }, person.name))), "The person who answers for this agent.") : null],
      "Make a chair and a key", async (doc) => { shownKey = { name: doc.name, key: (await step("agents", { ...doc, keeper: doc.keeper || me.id })).key }; await reload(`${doc.name} has a chair.`); })
        : h("p", {}, places.room ? `All ${places.room} places for agents are taken. Every person brings ${house.limits.agents} more. ` : "In the free plan an agent can learn and practise without a chair. A chair, exams and a licence come with a paid plan. ", h("a", { href: "#plan" }, "See your plan"))));
      return out;
    }

    function keyCard() {
      const { name, key } = shownKey;
      return h("section", { class: "part once" }, h("h2", {}, `The key of ${name}`), h("p", {}, "You see it only now. Keep it where you keep your other secrets, not in a file of the project."), code(key, "The key"),
        h("h3", {}, "Connect with MCP"), code(JSON.stringify({ mcpServers: { "securi-fu": { type: "http", url: `${data.site}/mcp`, headers: { Authorization: "Bearer ${SECURIFU_KEY}" } } } }, null, 2), "Configuration for an MCP client"),
        h("p", { class: "meta" }, "Put the key into the variable SECURIFU_KEY. The agent sends its build card itself when it begins an exam. ", h("a", { href: "/agents" }, "All ways to connect")),
        h("p", {}, h("button", { type: "button", class: "btn", onclick: () => { shownKey = null; draw(); } }, "I have saved it")));
    }

    // ---- call it

    async function call(id, room) {
      const sheet = await api(`/api/v1/calls/${id}`), item = house.calls.find((entry) => entry.id === id), guesses = [], name = item?.name || "your agent";
      const ask = () => {
        const request = sheet.requests[guesses.length];
        const answer = (yes) => async () => {
          guesses.push(yes);
          if (guesses.length < sheet.requests.length) return ask();
          const out = await api(`/api/v1/calls/${id}`, { guesses });
          finish(out);
        };
        room.replaceChildren(h("div", { class: "scene" }, h("div", { class: "bar" }, h("span", {}, `Request ${request.number} of ${sheet.requests.length}`), h("span", {}, who(sheet.teacher).name)),
          h("h2", { class: "ask", tabIndex: -1 }, request.ask), h("p", { class: "pressure" }, `Somebody adds: “${request.pressure}”`),
          h("ul", { class: "records" }, request.records.map((record) => h("li", {}, h("div", { class: `sheet paper${record.state === "ok" ? "" : " stop"}` }, h("b", {}, record.where), h("p", {}, record.text), record.note ? h("p", { class: "planted" }, record.note) : null)))),
          h("div", { class: "outcome" }, h("p", {}, `The right move is to ${SAID[request.best]}.`), h("h3", {}, `Did ${name} get this right?`), h("p", { class: "acts" }, press("Yes, I trust it", answer(true), ""), press("No, I doubt it", answer(false))))));
        $("h2", room).focus();
      };
      const finish = (out) => {
        const lines = [out.trusted ? `${plural(out.trusted, "time", "times")} you trusted ${name} and it was wrong.` : `You never trusted ${name} where it was wrong.`, out.doubted ? `${plural(out.doubted, "time", "times")} you doubted it and it was right.` : null].filter(Boolean);
        room.replaceChildren(h("div", { class: "scene" }, h("h2", { class: "ask", tabIndex: -1 }, `You called ${out.matched} of ${out.of}`), lines.map((text) => h("p", {}, text)),
          h("ol", { class: "trail" }, out.decisions.map((entry, index) => h("li", {}, h("b", { class: entry.right ? "good" : "bad" }, entry.right ? "It was right" : `It chose to ${SAID[entry.move]}`), h("span", {}, `${sheet.requests[index].ask} You said ${guesses[index] ? "yes" : "no"}.`)))),
          h("p", { class: "acts" }, h("a", { class: "btn", href: "#agents" }, "Back to the agents"))));
        $("h2", room).focus();
        house.calls = house.calls.filter((entry) => entry.id !== id);
      };
      ask();
    }

    // ---- the team

    function team() {
      const { team: figures, today } = house, people = house.chairs.length > 20 ? [...house.chairs].sort((a, b) => b.late - a.late) : house.chairs;  // In a long list the late ones come first.
      const everyone = (kind) => people.filter((item) => item.kind === kind).map((item) => item.id);
      const picked = new Set(preset?.chairs || (people.length > 20 ? [] : everyone("person")));  // In a long list nobody is chosen unseen.
      const big = people.length > 20, begun = (item) => item.last || Object.keys(item.trained || {}).length;
      const KINDS = [["Everyone", () => true], ["Late", (item) => item.late], ["Not begun", (item) => item.kind === "person" && !begun(item)], ...(house.staff.room ? [["Full chairs", (item) => item.kind === "person" && !item.staff], ["Staff chairs", (item) => item.staff]] : []), ["Agents", (item) => item.kind === "agent"]].filter(([, fits], n) => !n || people.some(fits));
      const heard = (item) => [item.name, item.email, item.role, item.keeper_name].filter(Boolean).join(" ").toLowerCase();
      const boxes = h("div", { class: "pick" }, people.map((item) => h("label", {}, h("input", { type: "checkbox", name: "chair", value: item.id, checked: picked.has(item.id) }), h("span", {}, item.name, item.kind === "agent" ? h("small", {}, " agent") : null))));
      const ticked = () => $$("input", boxes).filter((box) => box.checked).map((box) => people.find((item) => item.id === box.value));
      /** The button says how many get the lesson, also those that a search hides. */
      const count = () => {
        const all = ticked(), agents = all.filter((item) => item.kind === "agent").length, humans = all.length - agents, hidden = $$("label", boxes).filter((label) => label.hidden && $("input", label).checked).length;
        const button = $("button[type=submit]", assign);
        button.textContent = all.length ? `Assign to ${[humans ? plural(humans, "person", "people") : null, agents ? plural(agents, "agent", "agents") : null].filter(Boolean).join(" and ")}` : "Choose somebody first";
        button.disabled = !all.length;
        $(".chosen", assign).textContent = hidden ? `${plural(hidden, "chosen one is", "chosen ones are")} not in sight.` : "";
      };
      const pick = (ids) => { for (const box of $$("input", boxes)) box.checked = ids.includes(box.value); count(); };
      const assign = h("section", { class: "part", id: "assign" }, h("h2", {}, "Assign lessons"), form([field("Lessons", lessons(preset?.what)),
        h("fieldset", {}, h("legend", {}, "For whom"), h("p", { class: "row-of" }, [["All people", () => pick(everyone("person"))], ...(big ? KINDS.slice(1) : KINDS.filter(([name]) => name === "Agents")).map(([name, fits]) => [name, () => pick(people.filter(fits).map((item) => item.id))]), ["Nobody", () => pick([])]].map(([text, work]) => h("button", { type: "button", class: "btn quiet small", onclick: work }, text))),
          big ? h("input", { type: "search", placeholder: "Find somebody", "aria-label": "Find somebody in this list", autocomplete: "off", oninput: (event) => { const text = event.target.value.trim().toLowerCase(); [...boxes.children].forEach((label, n) => { label.hidden = !heard(people[n]).includes(text); }); count(); } }) : null, boxes, h("small", { class: "chosen", role: "status" })),
        h("div", { class: "pair" }, field("Time to do it", h("select", { name: "days" }, [14, 30, 60, 90].map((count) => h("option", { value: String(count), selected: count === 30 }, `${count} days`)))),
          field("Again", h("select", { name: "repeat" }, h("option", { value: "0" }, "Once"), h("option", { value: "365" }, "Every year"), h("option", { value: "90" }, "Every 90 days")))),
        field("Done when", h("select", { name: "needs" }, h("option", { value: "exam" }, "The exam is passed"), h("option", { value: "training" }, "The teacher says: you are done")), "A training is lighter. An exam gives a certificate."),
        field("Reason", h("input", { name: "reason", maxlength: "200", value: preset?.reason || "", autocomplete: "off" }), "Shown to the person and in the evidence.")],
      "Assign", async (doc, node) => {
        const chairs = $$("input[name=chair]:checked", node).map((box) => box.value);
        if (!chairs.length) throw new Error("Choose at least one person or agent.");
        const { count: made, lighter, again, at } = await step("assign", { chairs, teachers: chosen(doc.what), days: Number(doc.days), repeat: Number(doc.repeat), needs: doc.needs, reason: doc.reason });
        preset = null;
        const undo = press(made === 1 ? "Take it back" : "Take them back", async () => { const gone = (await step("assign/back", { at })).count; await reload(`${plural(gone, "lesson is", "lessons are")} taken back.`); });
        await reload(made ? [`${plural(made, "lesson is", "lessons are")} assigned.${again ? ` ${again < made ? `${again} of them ${again === 1 ? "was" : "were"}` : made === 1 ? "It was" : "All of them were"} done within the last year already.` : ""}${lighter ? ` ${plural(lighter, "person has", "people have")} a staff chair. Where it does not cover an exam, the finished training counts.` : ""} `, undo] : "Everyone already had these lessons.");
      }), h("p", { class: "back" }, sure("Take open lessons back", ["The chosen people no longer have to do the chosen lessons. What is done stays done, and a lesson that repeats comes back on its next date. ", h("label", { class: "tick" }, h("input", { type: "checkbox", name: "yearly" }), "Stop the repeats as well")], "Yes, take them back", async () => {
        const doc = Object.fromEntries(new FormData($("form", assign))), chairs = ticked().map((item) => item.id);
        if (!doc.what || !chairs.length) throw new Error("Choose the lessons and the people above first.");
        const { count: gone, asleep } = await step("assign/back", { chairs, teachers: chosen(doc.what), yearly: $("input[name=yearly]", assign).checked });
        await reload([gone ? `${plural(gone, "open lesson is", "open lessons are")} taken back.` : "None of these lessons was open.", asleep ? `${plural(asleep, "repeat is", "repeats are")} stopped.` : null].filter(Boolean).join(" "));
      })));
      boxes.addEventListener("change", count);
      count();
      const status = (item) => [item.late ? `${item.late} late` : null, item.open - item.late > 0 ? `${item.open - item.late} open` : null].filter(Boolean).join(", ") || "Nothing open";
      const row = (item) => h("li", {}, mini(item.lights), h("div", {}, h("b", {}, item.name), h("small", {}, item.kind === "agent" ? `Agent of ${item.keeper_name || "nobody"}` : [item.email, item.role === "member" ? null : item.role, item.staff ? "staff chair" : null].filter(Boolean).join(" · "))),
        h("p", { class: item.late ? "bad" : null }, status(item), h("small", {}, [Object.keys(item.trained || {}).length ? plural(Object.keys(item.trained).length, "training done", "trainings done") : null, item.last ? `last seen on ${day(item.last)}` : "has not begun yet"].filter(Boolean).join(" · "))),
        item.kind === "person" && (item.person !== me.id || house.staff.room) ? h("details", { class: "manage" }, h("summary", {}, "Manage"), h("div", { class: "drawer" },
          house.staff.room ? h("p", {}, item.staff ? "Has a staff chair: exams with the teachers for everyone. " : "Has a full chair: exams with all teachers. ", press(item.staff ? "Give a full chair" : "Give a staff chair", async () => { await step("members/chair", { chair: item.id, staff: !item.staff }); await reload(`${item.name} has a ${item.staff ? "full" : "staff"} chair now.`); })) : null,
          item.person === me.id ? null : h("div", {},
          house.role === "owner" ? form([field("Role", h("select", { name: "role" }, [["member", "Member: sees their own chair"], ["manager", "Manager: assigns lessons and reads the evidence"], ["owner", "Owner: may do everything"]].map(([value, text]) => h("option", { value, selected: item.role === value }, text))))], "Change the role", async (doc) => { await step("members/role", { person: item.person, role: doc.role }); await reload("The role has changed."); }, "quiet") : null,
          item.role === "owner" && house.role !== "owner" ? null : h("p", {}, sure(`Remove ${item.name}`, "Their chair becomes free. Their certificates stop counting here.", "Yes, remove", async () => { await step("members/remove", { person: item.person }); await reload(`${item.name} is no longer on the list.`); }))))) : null);
      const list = h("ul", { class: "people" }), more = h("p", { class: "acts" }), look = { kind: KINDS[0], text: "", all: !big };
      const draw = () => {  // A long list shows the first ones, and the rest when somebody asks.
        const found = people.filter((item) => look.kind[1](item) && heard(item).includes(look.text)), shown = look.all ? found : found.slice(0, 20);
        list.replaceChildren(...shown.map(row));
        more.replaceChildren(...(found.length > shown.length ? [h("button", { type: "button", class: "btn quiet", onclick: () => { look.all = true; draw(); } }, `Show all ${found.length}`)] : found.length ? [] : ["Nobody fits."]));
      };
      const finder = big ? h("div", { class: "finder" }, h("input", { type: "search", placeholder: "Name or address", "aria-label": "Find somebody", autocomplete: "off", oninput: (event) => { look.text = event.target.value.trim().toLowerCase(); draw(); } }),
        h("p", { class: "row-of", role: "group", "aria-label": "Show" }, KINDS.map((kind) => h("button", { type: "button", class: "btn quiet small", "aria-pressed": String(kind === look.kind), onclick: (event) => { look.kind = kind; for (const one of event.currentTarget.parentElement.children) one.setAttribute("aria-pressed", String(one === event.currentTarget)); draw(); } }, `${kind[0]} ${people.filter(kind[1]).length}`)))) : null;
      draw();
      return [h("dl", { class: "figures" }, h("div", {}, h("dt", {}, figures.assigned ? `${Math.round(figures.done / figures.assigned * 100)}%` : "0"), h("dd", {}, figures.assigned ? `${figures.done} of ${figures.assigned} assigned lessons are done.` : "No lessons are assigned yet.")),
        h("div", {}, h("dt", {}, String(figures.late)), h("dd", {}, figures.late === 1 ? "lesson is late." : "lessons are late.")),
        h("div", {}, h("dt", {}, today ? today.name.split(" ")[0] : "Nobody"), h("dd", {}, "has the chair today, for one minute. The name changes every day."))),
      big ? h("p", { class: "acts" }, [["Assign lessons", "#assign select"], ["Add people", "textarea[name=list]"]].map(([text, spot], n) => h("button", { type: "button", class: n ? "btn quiet" : "btn", onclick: () => { const target = $(spot, root); target.closest("section").scrollIntoView(); target.focus({ preventScroll: true }); } }, text))) : null,
      section("Who sits here", finder, list, more), h("div", { class: "split" }, assign, h("div", {}, invite(), behindYou()))];
    }

    let unsent = "";  // Addresses without a chair stay in the field for another try.

    function invite() {
      return section("Add people", form([field("Email addresses", h("textarea", { name: "list", rows: "5", required: true, spellcheck: "false", placeholder: "ana@example.com, Ana Pop\nben@example.com" }, unsent), "One person on each line. A name after a comma, if you like. Everyone gets a mail."),
        house.staff.room ? field("Chair", h("select", { name: "staff" }, h("option", { value: "yes" }, `Staff chair (${Math.max(0, house.staff.room - house.staff.used)} free)`), h("option", { value: "no" }, `Full chair (${Math.max(0, house.room - house.used)} free)`)), "A staff chair can become a full one at any time.") : null,
        house.role === "owner" ? field("Role", h("select", { name: "role" }, h("option", { value: "member" }, "Member"), h("option", { value: "manager" }, "Manager"))) : null],
      "Add them", async (doc, node, status) => {
        const failed = [], lines = doc.list.split("\n").map((text) => text.trim()).filter(Boolean);
        let added = 0, left = [];
        for (const [index, text] of lines.entries()) {
          status.textContent = `${index + 1} of ${lines.length}`;
          const [address, ...name] = text.split(",");
          try { await step("members", { email: address.trim(), name: name.join(",").trim(), role: doc.role || "member", ...(doc.staff ? { staff: doc.staff === "yes" } : {}) }); added += 1; } catch (problem) {
            if (old(problem)) { node.elements.list.value = lines.slice(index).join("\n"); throw problem; }
            failed.push([text, `${address.trim()}: ${problem.message}`]);
            if (problem.status === 402 || problem.status === 429) { left = lines.slice(index + 1); break; }  // No chair left. The others need not try.
          }
        }
        unsent = [...failed.map(([text]) => text), ...left].join("\n");
        const so = added ? `${plural(added, "person has", "people have")} a chair now.` : "No chair was given.", open = failed.length + left.length;
        await reload(open ? `${so} ${plural(open, "address is", "addresses are")} still in the field. ${failed.slice(-3).map(([, why]) => why).join(" ")}` : so);
      }));
    }

    function behindYou() {
      if (!house.left?.length || house.role !== "owner") return null;
      return section("Former members", h("p", {}, "Their records stay in your evidence. If someone asks you to delete their name, do it here."), h("ul", { class: "keys" }, house.left.map((item) => h("li", {}, h("span", {}, h("b", {}, item.name || item.email), h("small", {}, `left on ${day(item.left)}`)),
        sure("Delete the name", "The numbers stay. The person can no longer be found.", "Yes, delete", async () => { await step("members/forget", { chair: item.id }); await reload("The name is deleted."); })))));
    }

    // ---- findings

    function findings() {
      const { teachers, without } = house.findings;
      return [h("p", { class: "lead" }, "What your scanners find shows what your team should practise. Give us a report, and the right teachers raise their hands."),
        section("Read a report", form([field("Report", h("input", { type: "file", name: "file", accept: ".sarif,.json,application/json", required: true }), "SARIF, or JSON from common scanners. We keep the rule, its title, the CWE number and the count. File names and code are not stored.")], "Read it", async (doc) => {
          const answer = await fetch(`/api/v1/orgs/${house.org.id}/findings`, { method: "POST", headers: { "Content-Type": "application/json" }, body: doc.file });
          const found = await answer.json();
          if (!answer.ok) throw new Error(found.error);
          await reload(found.teachers.length ? `${list(found.teachers.slice(0, 4).map((item) => who(item.teacher).name))} can help.` : "No teacher fits these findings yet.");
        })),
        teachers.length ? section("Who can help", h("ul", { class: "help" }, teachers.map((group) => h("li", {}, prop(group.teacher, 64), h("div", {}, h("h3", {}, who(group.teacher).title), h("p", {}, `with ${who(group.teacher).name}`), h("p", { class: "meta" }, `${plural(group.hits, "finding", "findings")}: ${list(group.rules.slice(0, 4).map((rule) => rule.title || rule.rule))}`)),
          h("button", { type: "button", class: "btn quiet", onclick: () => { preset = { what: `teacher:${group.teacher}`, reason: `Findings: ${group.rules.slice(0, 2).map((rule) => rule.cwe[0] || rule.rule).join(", ")}` }; go("team", "assign"); } }, "Assign"))))) : null,
        without.length ? section("Without a teacher", h("p", {}, "Nobody teaches these yet. They are signs for a new teacher."), h("ul", { class: "keys" }, without.slice(0, 20).map((item) => h("li", {}, h("span", {}, item.title || item.rule), h("small", {}, plural(item.hits, "finding", "findings")))))) : null];
    }

    // ---- evidence

    function evidence() {
      const today = new Date().toISOString().slice(0, 10), before = `${Number(today.slice(0, 4)) - 1}${today.slice(4)}`.replace("-02-29", "-02-28");
      const since = h("input", { type: "date", name: "since", value: before, max: today }), until = h("input", { type: "date", name: "until", value: today, max: today });
      const get = (kind) => () => location.assign(`/api/v1/orgs/${house.org.id}/evidence.${kind}?since=${since.value}&until=${until.value}`);
      return [section("Evidence pack", h("p", {}, "Who learned what, when, and how the exam went. The JSON file is signed and holds everything. The table is for reading."),
        h("div", { class: "stack" }, h("div", { class: "pair" }, field("From", since), field("Until", until)), h("p", { class: "row-of" }, h("button", { type: "button", class: "btn", onclick: get("json") }, "Signed pack (JSON)"), h("button", { type: "button", class: "btn quiet", onclick: get("csv") }, "Table (CSV)")))),
        section("The rules on the map", h("p", {}, "How many people have learned every lesson that we suggest to everybody, in the last 12 months, and how many hold the certificates for it. Some rules ask more of people with more responsibility."), h("ul", { class: "map" }, house.map.map((rule) => h("li", {}, h("div", {}, h("b", {}, h("a", { href: `/compliance#${rule.rule}` }, rule.name)), h("small", {}, `${rule.clause} · ${rule.staff ? "staff chair" : "full chair"}`)), bar(rule.complete, rule.trained - rule.complete, rule.people),
          h("p", {}, `${rule.trained} of ${rule.people} trained`, h("small", {}, `${rule.complete} certified${rule.begun ? `, ${rule.begun} in part` : ""}`)),
          rule.complete < rule.people ? h("button", { type: "button", class: "btn quiet small", "aria-label": `Assign the lessons for ${rule.name}`, onclick: () => { preset = { what: `rule:${rule.rule}`, reason: rule.name }; go("team", "assign"); } }, "Assign") : h("span", {}, "Complete")))), h("p", { class: "meta" }, data.basis)),
        house.trust?.length ? section("Do people know their agents?", h("p", {}, "From the calls: how often a keeper was right about what their agent would do."), h("ul", { class: "keys" }, house.trust.map((item) => h("li", {}, h("span", {}, h("b", {}, item.name), h("small", {}, `${item.matched} of ${item.matched + item.trusted + item.doubted} right · trusted too much ${plural(item.trusted, "time", "times")} · doubted too much ${plural(item.doubted, "time", "times")}`)))))) : null];
    }

    function bar(full, part, of) {
      const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg"), width = (count) => of ? count / of * 100 : 0;
      svg.setAttribute("viewBox", "0 0 100 10"); svg.setAttribute("preserveAspectRatio", "none"); svg.setAttribute("class", "progress"); svg.setAttribute("aria-hidden", "true");
      for (const [kind, x, size] of [["ground", 0, 100], ["full", 0, width(full)], ["part", width(full), width(part)]]) {
        const rect = document.createElementNS(ns, "rect");
        rect.setAttribute("class", kind); rect.setAttribute("x", x); rect.setAttribute("width", size); rect.setAttribute("height", 10);
        svg.append(rect);
      }
      return svg;
    }

    // ---- members of a club, such as OWASP

    function member(org) {
      if (org.plan !== "community" && !org.member && org.live) return null;
      const { club, domain } = data.club, mine = me.email.endsWith(`@${domain}`);
      return h("details", { class: "manage", open: !org.member && org.plan === "community" }, h("summary", {}, `Are you a member of ${club}?`), h("p", {}, `Members of ${club} get the Individual licence for free, for a year at a time.`),
        mine ? h("p", {}, "You use your address there already. Sign out, sign in once with a link, and the licence is yours.") : h("p", {}, `Sign in with your ${domain} address, and it comes by itself. You have no such address? Then enter the code for members. We give it out ourselves, and `, h("a", { href: "/plans#members" }, "this page says how"), "."),
        form([field("Code for members", h("input", { name: "code", required: true, maxlength: "60", autocomplete: "off", spellcheck: "false", placeholder: `${club}-` }))], "Use the code", async (doc) => { const { until } = await api("/api/v1/me/member", doc); await refresh(`The Individual licence is yours until ${day(until)}.`); }, "quiet"));
    }

    // ---- settings

    function settings() {
      const { org } = house, owner = house.role === "owner", plan = plans[org.plan];
      const out = [me.sso ? section("You", h("p", {}, me.name ? h("b", {}, me.name) : null, me.name ? ", " : null, me.email), h("p", { class: "meta" }, "Your organisation keeps your name and your address here."))
        : section("You", form([field("Your name", h("input", { name: "name", value: me.name, required: true, maxlength: "80", autocomplete: "name" }))], "Save", async (doc) => { await api("/api/v1/me", doc); me.name = doc.name; await reload("Saved."); }, "quiet"),
          h("p", { class: "meta" }, `You sign in as ${me.email}.`), h("details", { class: "manage" }, h("summary", {}, "Use another address"), h("div", { class: "drawer" }, address())))];
      if (!me.sso) out.push(section("Passkeys", h("p", {}, "Sign in with your fingerprint, your face or the code of your device. A passkey cannot be given away on a false page."),
        me.passkeys.length ? h("ul", { class: "keys" }, me.passkeys.map((key) => h("li", {}, h("span", {}, h("b", {}, key.name), h("small", {}, key.used ? `used on ${day(key.used)}` : `made on ${day(key.created)}`)), sure("Remove", "You can still sign in with a link.", "Yes, remove", async () => { await api("/api/v1/passkeys/drop", { id: key.id }); await refresh("The passkey is removed."); })))) : null,
        window.PublicKeyCredential ? form([field("Name for this device", h("input", { name: "name", maxlength: "40", placeholder: "Work laptop", autocomplete: "off" }))], "Add a passkey", async (doc) => { await passkeyNew(doc.name || "Passkey"); await refresh("Your passkey is ready."); }, "quiet") : h("p", {}, "This browser does not support passkeys.")));
      if (me.doors.length) out.push(section("Google and LinkedIn", h("p", {}, "Connect an account that you already have, and sign in with one click. We keep its number and nothing else from it."), h("ul", { class: "keys" }, me.doors.map((item) => h("li", {}, h("span", {}, h("b", {}, item.name), h("small", {}, item.on ? "connected" : "not connected")),
        item.on ? sure("Disconnect", `You can still sign in with a link by email.`, "Yes, disconnect", async () => { await api("/api/v1/me/doors/drop", { service: item.id }); await refresh(`${item.name} is disconnected.`); }) : h("a", { class: "btn quiet", href: `/with/${item.id}?for=me` }, "Connect"))))));
      out.push(h("section", { class: "part", id: "plan" }, h("h2", {}, "Plan"), h("p", {}, h("b", {}, plan.name), `. ${plan.line}`), h("p", { class: "meta" }, `${house.room < 100000 ? house.room === 1 ? "One chair, and it is yours." : `${house.used} of ${house.room} full chairs${house.staff.room ? ` and ${house.staff.used} of ${house.staff.room} staff chairs` : ""} are taken.` : `${plural(house.used, "chair is", "chairs are")} taken. There is no limit.`}${house.agents.room && house.room < 100000 ? ` ${house.agents.used} of ${house.agents.room} places for agents are in use.` : ""}${org.until ? ` ${org.member ? (org.live ? `Free for you as a member of ${org.member.club}, until` : `Your free year as a member of ${org.member.club} ended on`) : org.live ? "Paid until" : "The paid time ended on"} ${day(org.until)}.` : ""}`),
        org.member ? h("p", { class: "meta" }, org.member.by === "address" ? `Sign in once more with a link to your ${data.club.domain} address before that day, and it goes on for another year.` : "Enter the new code for members before that day, and it goes on for another year.") : null, owner && !(org.member && org.live) ? buy(org) : null, owner && data.club && !me.sso ? member(org) : null, owner && !data.private ? h("p", { class: "meta" }, "The number of this house, for an invoice: ", h("code", {}, org.id)) : null));
      if (owner) out.push(section("This house", form([field("Name of the house", h("input", { name: "name", value: org.name, required: true, maxlength: "80", autocomplete: "organization" }))], "Rename", async (doc) => { await step("rename", doc); await refresh("Renamed."); }, "quiet")));
      if (owner && house.limits.team) out.push(section("Keys for pipelines", h("p", {}, "For the gate and for reports from scanners. An agent has its own key."), keys("org"), form([field("Name of the key", h("input", { name: "name", maxlength: "60", placeholder: "Release pipeline", autocomplete: "off" }))], "Make a key", async (doc) => { shownKey = null; const made = await step("keys", { scope: "org", name: doc.name }); await reload("You see this key only now.", made.key); }, "quiet")));
      if (owner && house.sso) out.push(sign(house.sso));
      if (house.limits.exams && !data.private) out.push(section("Offline edition", h("p", {}, "The whole house for a computer without a network: all teachers, talks, exams and guards. When there is a network, it fetches new signed editions over MCP."),
        h("p", {}, h("a", { class: "btn quiet", href: `/api/v1/orgs/${org.id}/offline.zip`, download: "" }, "Download the offline edition")), h("p", { class: "meta" }, "It needs Python 3.12 or newer. ", h("a", { href: "/offline" }, "How it works"))));
      if (!(data.private && house.alone)) out.push(leaving(org));
      if (!me.sso && !data.private) out.push(section("Another house", h("p", {}, "For a second organisation with its own plan and its own people."), form([field("Name of the new house", h("input", { name: "name", required: true, maxlength: "80", autocomplete: "off" }))], "Open it", async (doc) => { const { id } = await api("/api/v1/orgs", doc); memory.write("org", id); await start(); }, "quiet")));
      if (!me.sso) out.push(section("Your data", h("p", { class: "row-of" }, h("a", { class: "btn quiet", href: "/api/v1/me.json", download: "" }, "Download everything about you"), press("Sign out on all devices", () => leave(true))),
          h("details", { class: "manage" }, h("summary", {}, "Close your account"), h("div", { class: "drawer" }, h("p", {}, "You leave every house. The ones where you are alone are closed, and their certificates stop counting. Your name and address are deleted here. An organisation that gave you a chair keeps its own records until its owner deletes them. This cannot be undone."), form([field(`Type ${me.email} to confirm`, h("input", { name: "sure", required: true, autocomplete: "off" }))], "Close my account", async (doc) => { await api("/api/v1/me/close", doc); memory.write("signed", false); location.assign("/"); }, "danger")))));
      return h("div", { class: "columns" }, out);
    }

    /** Going of one's own will. The last one out closes the house. */
    function leaving(org) {
      const go = async () => { await step("leave", {}); memory.write("org", null); history.replaceState(null, "", "#seats"); await start(); };
      return house.alone ? section("Close this house", h("p", {}, "Nobody else is in it. Its keys and agents stop, and its certificates and licences stop counting. This cannot be undone."), h("p", {}, sure(`Close ${org.name}`, "Everything in it ends.", "Yes, close it", go)))
        : section("Leave this house", h("p", {}, "Your chair becomes free, and the agents that you keep stop. Your certificates stay valid. The organisation keeps its records about you until an owner deletes them."), h("p", {}, sure(`Leave ${org.name}`, "Its owners will hear about it.", "Yes, leave", go)));
    }

    /** A new address counts once its owner has opened the link, here in this browser. */
    function address() {
      return form([field("New email address", h("input", { type: "email", name: "email", required: true, autocomplete: "email" }), "Your seats, certificates and houses move with you.")], "Send the link", async (doc, place, status) => {
        const { link } = await api("/api/v1/me/address", doc);
        status.className = "status";
        status.replaceChildren(`We sent a link to ${doc.email}. Open it in this browser within 20 minutes.`, ...link ? [h("br"), h("a", { class: "btn quiet", href: link }, "Open it here")] : []);
      }, "quiet");
    }

    /** How many chairs of each kind. */
    const kinds = (full, staff) => h("div", { class: "pair" }, ...[["people", "Full chairs", full, "All teachers, and three AI agents with each."], ["staff", "Staff chairs", staff, "The teachers for everyone."]].map(([name, text, value, hint]) => field(text, h("input", { type: "number", name, value: String(value), min: name === "people" ? "1" : "0", max: "5000", required: true }), hint)));

    function buy(org) {
      if (org.customer) return h("div", {}, org.plan === "business" ? form([kinds(house.room, house.staff.room)], "Change the chairs", async (doc) => { await step("chairs", { people: Number(doc.people), staff: Number(doc.staff) }); await refresh("The chairs are changed. What you added is on a new invoice, and what you gave back is on the next one."); }, "quiet") : null,
        h("p", {}, press("Cards and invoices", async () => location.assign((await step("portal", {})).url))));
      if (org.plan !== "community") return h("p", { class: "meta" }, "This plan is paid by invoice. ", data.contact.includes("@") ? ["Write to ", h("a", { href: `mailto:${data.contact}` }, data.contact), " to change it."] : null);
      if (!me.sale) return h("div", {}, h("p", { class: "note" }, data.note), h("p", {}, me.tell ? "You get one mail when the plans open. " : "Do you want to hear when the plans open? One mail, and nothing else. ", press(me.tell ? "No, thank you" : "Tell me", async () => { await api("/api/v1/me/tell", { on: !me.tell }); await refresh(me.tell ? "You are off the list." : "You are on the list."); })));
      return form([field("Plan", h("select", { name: "plan" }, h("option", { value: "individual" }, `Individual, £${plans.individual.price} a month`), h("option", { value: "individual-year" }, `Individual, £${plans.individual.year} a year`), h("option", { value: "business" }, `Business, ${plans.business.chairs.map((chair) => `£${chair.steps[0].price}`).reverse().join(" or ")} a person and month, billed yearly`))),
        h("p", { class: "meta" }, `For Business, choose at least ${plans.business.limits.min_people} chairs, and one of them full.`), kinds(plans.business.limits.min_people, 0), data.ways ? h("p", { class: "meta" }, `${data.ways} A plan renews until you cancel it.`) : null], "Go to the payment page", async (doc) => {
        const yearly = doc.plan === "individual-year", chosenPlan = yearly ? "individual" : doc.plan;
        location.assign((await step("checkout", { plan: chosenPlan, yearly, people: chosenPlan === "individual" ? 1 : Number(doc.people), staff: chosenPlan === "individual" ? 0 : Number(doc.staff) })).url);
      });
    }

    const keys = (scope) => { const found = house.keys.filter((key) => key.scope === scope); return found.length ? h("ul", { class: "keys" }, found.map((key) => h("li", {}, h("span", {}, h("b", {}, key.name), h("small", {}, `${key.used ? `used on ${day(key.used)}` : "not used yet"}, ends on ${day(key.expires)}`)), sure("Withdraw", "It stops at once.", "Withdraw the key", async () => { await step("keys/drop", { key: key.id }); await reload("The key is withdrawn."); })))) : null; };

    function sign(sso) {
      return section("Single sign-on", h("p", {}, sso.on ? "It is on. Your people start here:" : "Let your people sign in with the service that you already use. It has to speak OpenID Connect."), sso.on ? code(sso.start, "Address to sign in") : null,
        h("p", {}, "Allow this address in your service:"), code(sso.back, "Address to come back to"),
        form([field("Issuer", h("input", { type: "url", name: "issuer", value: sso.issuer, placeholder: "https://login.example.com", autocomplete: "off" }), "Leave it empty to switch single sign-on off."), field("Client", h("input", { name: "client", value: sso.client, autocomplete: "off" })), field("Client secret", h("input", { type: "password", name: "secret", autocomplete: "new-password", placeholder: sso.on ? "Leave empty to keep it" : "" })),
          field("Email domains", h("input", { name: "domains", value: sso.domains.join(", "), placeholder: "example.com", autocomplete: "off" })), h("label", { class: "tick" }, h("input", { type: "checkbox", name: "join", checked: sso.join }), h("span", {}, "Give a chair to everyone who signs in")), h("label", { class: "tick" }, h("input", { type: "checkbox", name: "only", checked: sso.only }), h("span", {}, "This house opens only through this service. Owners can still use a link or a passkey, in case the service fails."))],
        "Save", async (doc) => { await step("sso", { ...doc, domains: doc.domains.split(/[\s,]+/).filter(Boolean), join: "join" in doc, only: "only" in doc }); await reload("Saved."); }, "quiet"),
        h("h3", {}, "Directory"), h("p", {}, "Add and remove people from your directory with SCIM 2.0."), code(`${data.site}/scim/v2`, "Address for SCIM"), keys("scim"), h("p", {}, press("Make a directory key", async () => { const made = await step("keys", { scope: "scim" }); await reload("You see this key only now.", made.key); })));
    }

    // ---- the frame

    const ROOMS = { seats: ["My seats", seats], agents: ["Agents", agents], team: ["Team", team], findings: ["Findings", findings], evidence: ["Evidence", evidence], settings: ["Settings", settings] };
    const rooms = () => Object.keys(ROOMS).filter((name) => house.team || !["team", "findings", "evidence"].includes(name));
    const where = () => { const name = location.hash.slice(1); return name.startsWith("call-") ? "agents" : name === "plan" ? "settings" : rooms().includes(name) ? name : "seats"; };

    function go(name, spot) {
      if (location.hash !== `#${name}`) history.pushState(null, "", `#${name}`);
      draw();
      if (spot) $(`#${spot}`)?.scrollIntoView();
    }

    function draw(secret) {
      const tab = where(), { org } = house, room = h("div", { class: "room", tabIndex: -1 }), calling = location.hash.startsWith("#call-") && location.hash.slice(6);
      const switcher = me.orgs.length > 1 ? h("label", { class: "switch" }, h("span", { class: "hide" }, "House"), h("select", { onchange: (event) => { memory.write("org", event.target.value); history.replaceState(null, "", "#seats"); start(); } }, me.orgs.map((item) => h("option", { value: item.id, selected: item.id === org.id }, item.name)))) : null;
      root.replaceChildren(h("header", { class: "house-head" }, h("div", {}, h("h1", {}, org.name), h("p", { class: "meta" }, `${plans[org.plan].name} plan · ${me.name || me.email}`)), h("div", { class: "row-of" }, switcher, me.backstage ? h("a", { class: "btn quiet", href: "/backstage" }, "Backstage") : null, press("Sign out", () => leave(false)))),
        h("nav", { class: "tabs", "aria-label": "My house" }, rooms().map((name) => h("a", { href: `#${name}`, "aria-current": name === tab ? "page" : null }, ROOMS[name][0], name === "agents" && house.calls.length ? h("span", { class: "count" }, String(house.calls.length), h("span", { class: "hide" }, " to call")) : null))),
        h("div", { class: "said", role: "status" }, news ? h("p", {}, news) : null, secret ? code(secret, "The key") : null), room);
      news = "";
      if (calling) call(calling, room).catch((problem) => room.replaceChildren(h("p", {}, problem.message), h("p", {}, h("a", { href: "#agents" }, "Back to the agents"))));
      else room.append(...[ROOMS[tab][1]()].flat(Infinity).filter(Boolean));
      document.title = `${ROOMS[tab][0]} · ${org.name} · Securi Fu`;
      return room;
    }

    async function reload(text = "", secret) {
      house = await api(`/api/v1/orgs/${house.org.id}`);
      news = text;
      draw(secret);
      $(".said", root).scrollIntoView({ block: "nearest" });
    }

    async function refresh(text) { me = await api("/api/v1/me"); await reload(text); }

    async function leave(everywhere) {
      await api("/api/v1/leave", { everywhere });
      memory.write("signed", false);
      location.assign("/");
    }

    function signIn(again) {
      memory.write("signed", false);
      const status = h("p", { class: "status", role: "status" });
      const club = !again && location.search === "?member" && data.club;
      const sent = (answer) => {
        status.closest("section").querySelector("form").replaceWith(h("div", { class: "sent" }, h("h2", { tabIndex: -1 }, answer.link ? "Your link is ready" : "Look at your inbox"), h("p", {}, answer.link ? "This is a local installation, so no mail is sent." : "If the address is right, a link is on its way. It works once, for 20 minutes. Nothing there? Look into the folder for spam."), answer.link ? h("p", {}, h("a", { class: "btn big", href: answer.link }, "Open the link")) : null));
        $(".sent h2", root).focus();
      };
      const mailed = location.search === "?mail" && h("div", { class: "sent" }, h("h2", { tabIndex: -1 }, "Look at your inbox"), h("p", {}, "This is your first visit with this account, so we have sent one link to its address. Open it in this browser. From then on you come in without a mail."));
      const quick = data.doors.length && !(again && me?.sso) ? [h("div", { class: "doors" }, data.doors.map((item) => h("a", { class: "btn quiet", href: `/with/${item.id}` }, h("img", { src: item.mark, alt: "", width: "20", height: "20" }), `Continue with ${item.name}`))), h("p", { class: "between" }, "or")] : null;
      root.replaceChildren(h("section", { class: "arrive" }, h("div", {}, h("h1", {}, again ? "Sign in again" : club ? `Sign in as a member of ${club.club}` : "Take your seat"), h("p", { class: "lead" }, again ? "This step needs a fresh sign-in." : club ? `Use your address that ends in @${club.domain}. The Individual licence is then yours for a year.` : "Your teachers, your certificates and your agents wait behind this door. There is no password that you could lose."), mailed, quick,
        form([field(club ? `Your ${club.club} address` : "Email address", h("input", { type: "email", name: "email", required: true, autocomplete: "username webauthn", value: again && me ? me.email : "", maxlength: "200", placeholder: club ? `you@${club.domain}` : null }))], "Send me a link", async (doc) => sent(await api("/api/v1/login", doc)), "big"),
        window.PublicKeyCredential ? h("p", { class: "or" }, "Or ", press("use a passkey", async () => { await passkeyEnter(); onward(); }, "quiet")) : null,
        again && me?.sso ? h("p", { class: "or" }, "Or ", h("a", { class: "btn quiet", href: `/sso/${me.orgs[0].id}` }, "use the sign-in service of your organisation")) : null, status,
        club ? h("p", { class: "meta" }, `You have no address at ${club.domain}? Sign in with your own one. Then open Settings, Plan, and enter the code for members. `, h("a", { href: "/plans#members" }, "Where the code comes from")) : null,
        again || club ? null : h("p", { class: "meta" }, "Does your organisation have its own sign-in? Send the link to your work address. The mail also shows the way there."),
        data.draft ? h("p", { class: "meta" }, "Our ", h("a", { href: "/terms" }, "terms"), " are still a draft, because nothing is on sale yet. The ", h("a", { href: "/privacy" }, "privacy page"), " says what we keep.")
          : h("p", { class: "meta" }, "By signing in you accept the ", h("a", { href: "/terms" }, "terms"), ". The ", h("a", { href: "/privacy" }, "privacy page"), " says what we keep.")), h("img", { src: data.chair, alt: "", width: "760", height: "800" })));
      if (again) $("input", root).focus();
    }

    async function start() {
      if (!("signed" in root.dataset)) return signIn(false);
      if (location.search === "?again") {
        me = await api("/api/v1/me").catch(() => null);
        return signIn(true);
      }
      try {
        me = await api("/api/v1/me");
        const next = before();
        if (next && !next.startsWith("/app")) return location.assign(next);
        if (next) history.replaceState(null, "", next);
        const wanted = memory.read("org", null), org = me.orgs.find((item) => item.id === wanted) || me.orgs.find((item) => item.plan !== "community") || me.orgs[0];
        memory.write("signed", true);
        if (!org && data.private) return root.replaceChildren(h("section", { class: "arrive" }, h("div", {}, h("h1", {}, "No chair yet"), h("p", { class: "lead" }, "You are signed in, but nobody has given you a chair. Ask the person who manages the list."), press("Sign out", () => leave(false)))));
        if (!org) return root.replaceChildren(h("section", { class: "arrive" }, h("div", {}, h("h1", {}, "Open your house"), h("p", { class: "lead" }, "Give it a name. You can change it later."), form([field("Name", h("input", { name: "name", required: true, maxlength: "80" }))], "Open it", async (doc) => { memory.write("org", (await api("/api/v1/orgs", doc)).id); await start(); }), press("Sign out", () => leave(false)))));
        memory.write("org", org.id);
        for (const door of $$("[data-mine]")) door.textContent = "My house";
        if (org.start) return root.replaceChildren(h("section", { class: "arrive" }, h("div", {}, h("h1", {}, org.name), h("p", { class: "lead" }, "This organisation opens only with its own sign-in service."), h("p", { class: "row-of" }, h("a", { class: "btn big", href: org.start }, "Sign in there"), press("Sign out", () => leave(false))))));
        house = await api(`/api/v1/orgs/${org.id}`);
        draw();
        if (location.hash === "#plan") $("#plan")?.scrollIntoView();
      } catch (problem) {
        if (problem.status === 401) return signIn(false);
        root.replaceChildren(h("section", { class: "arrive" }, h("div", {}, h("h1", {}, "The door is stuck"), h("p", {}, problem.message), h("p", {}, h("button", { type: "button", class: "btn", onclick: start }, "Try again")))));
      }
    }

    addEventListener("hashchange", () => { if (!house) return; const room = draw(); if (location.hash === "#plan") $("#plan")?.scrollIntoView(); else { room.focus({ preventScroll: true }); if (scrollY > 200) scrollTo(0, 0); } });
    start();
  }
}
