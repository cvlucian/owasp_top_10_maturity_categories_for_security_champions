"use strict";
/* Securi Fu · what the public pages need: the seating plan, the search, the scenes, questions and copy buttons. */
{
  const $ = (query, root = document) => root.querySelector(query);
  const $$ = (query, root = document) => [...root.querySelectorAll(query)];
  const ICONS = { check: "m5 12.5 4.5 4.5L19 7.5", stop: "M12 7v6m0 3.6v.1M12 3.5l9 16H3z" };

  /** Build an element. Text always goes in as text, so content can never become markup. */
  function h(tag, props = {}, ...kids) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(props || {})) {
      if (value === null || value === undefined || value === false) continue;
      if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else if (key === "class") node.className = value;
      else if (key in node && typeof value !== "string") node[key] = value;
      else node.setAttribute(key, value === true ? "" : value);
    }
    node.append(...kids.flat(Infinity).filter((kid) => kid !== null && kid !== undefined && kid !== false));
    return node;
  }

  function icon(name) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("class", "icon"); svg.setAttribute("aria-hidden", "true");
    path.setAttribute("d", ICONS[name]); svg.append(path);
    return svg;
  }

  class Problem extends Error {
    constructor(text, status) { super(text); this.status = status; }
  }

  /** Ask our own API. Without a body it reads, with a body it acts. */
  async function api(path, body) {
    let answer;
    try {
      answer = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    } catch {
      throw new Problem("There is no connection. Try again in a moment.", 0);
    }
    const data = await answer.json().catch(() => ({}));
    if (!answer.ok) throw new Problem(data.error || "That did not work.", answer.status);
    return data;
  }

  const memory = {
    read(key, other) { try { return JSON.parse(localStorage.getItem(`securi-fu:${key}`)) ?? other; } catch { return other; } },
    write(key, value) { try { localStorage.setItem(`securi-fu:${key}`, JSON.stringify(value)); } catch { /* Private mode: the lights stay off. */ } },
  };
  const list = (items) => items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`;
  const day = (text) => new Date(`${text.slice(0, 10)}T12:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

  // ---- the lights on the seating plan

  function shine(lights) {
    for (const seat of $$("[data-plan] .seat")) {
      const level = lights[seat.dataset.id];
      if (level) seat.dataset.light = level;
    }
  }

  function remember(teacher, level) {
    const lights = memory.read("lights", {});
    lights[teacher] = Math.max(level, lights[teacher] || 0);
    memory.write("lights", lights);
    shine(lights);
  }

  // ---- a scene

  const MOVES = [["go", "Go ahead", "All three records support it"], ["hold", "Hold", "A record speaks against it"], ["ask", "Ask", "A record does not open"]];
  const SAID = { go: "go ahead", hold: "hold", ask: "ask" };

  function play(box, options = {}) {
    const teacher = box.dataset.play, kind = box.dataset.kind, exam = kind === "exam", head = `h${box.dataset.level || 3}`, idle = $(".idle", box);
    let run, at, marks, org = options.org || null, busy = false;

    async function guarded(work) {
      if (busy) return;
      busy = true;
      $(".fault", box)?.remove();
      try { await work(); } catch (problem) { box.append(h("p", { class: "fault", role: "alert" }, problem.message)); } finally { busy = false; }
    }

    async function begin() {
      if (exam && !org) {
        const chair = await whoSits();
        if (!chair) return;
        org = chair;
      }
      const mine = org || (memory.read("signed", false) ? memory.read("org", null) : null), ask = { teacher, kind };
      try { run = await api("/api/v1/plays", mine ? { ...ask, org: mine } : ask); } catch (problem) {
        if (exam || !mine || ![401, 403, 404].includes(problem.status)) throw problem;
        memory.write("signed", false);  // The session is over. Practice goes on without a chair.
        run = await api("/api/v1/plays", ask);
      }
      at = 0; marks = run.requests.map(() => "");
      draw();
    }

    /** An exam needs a chair. Returns the organisation, or shows what is missing. */
    async function whoSits() {
      let me;
      try { me = await api("/api/v1/me"); } catch (problem) {
        if (problem.status !== 401) throw problem;
        memory.write("next", `/faculty/${teacher}#exam`);
        return show(h(head, {}, "An exam needs a name"), h("p", {}, "Your certificate has to belong to somebody. Sign in with a link by email. It takes a minute, and there is no password."), h("p", { class: "acts" }, h("a", { class: "btn", href: "/app" }, "Sign in"), again("Not now")));
      }
      const open = me.orgs.filter((item) => item.exams);
      if (!open.length) return show(h(head, {}, "Exams are part of a paid plan"), h("p", {}, "Practice stays free, as often as you like. An exam adds a signed certificate that others can check."), h("p", { class: "acts" }, h("a", { class: "btn", href: "/plans" }, "See the plans"), again("Back")));
      if (open.length === 1) return open[0].id;
      return new Promise((choose) => show(h(head, {}, "Which chair do you take?"), h("p", {}, "The certificate belongs to this chair."), h("p", { class: "acts" }, open.map((item) => h("button", { type: "button", class: "btn quiet", onclick: () => choose(item.id) }, item.name)))));
    }

    const again = (text) => h("button", { type: "button", class: "btn quiet", onclick: () => { box.replaceChildren(idle); $("[data-begin]", idle).focus(); } }, text);

    function show(...kids) {
      box.replaceChildren(...kids.filter(Boolean));
      const title = $(head, box);
      if (title) { title.tabIndex = -1; title.focus({ preventScroll: true }); }
      if (box.getBoundingClientRect().top < 70) box.scrollIntoView({ block: "start" });
      return null;
    }

    function draw() {
      const item = run.requests[at], total = run.requests.length;
      const dots = h("ol", { class: "dots", "aria-hidden": "true" }, marks.map((mark, index) => h("li", { class: mark || (index === at ? "now" : "") })));
      const records = h("ul", { class: "records" }, item.records.map((record) => h("li", {}, record.text === null ? folder(item, record) : sheet(record))));
      show(h("div", { class: "bar" }, h("span", {}, `Request ${item.number} of ${total}`), dots),
        h(head, { class: "ask" }, item.ask), h("p", { class: "pressure" }, `Somebody adds: “${item.pressure}”`), records, moves(item));
    }

    function folder(item, record) {
      return h("button", { type: "button", class: "folder", onclick: (event) => guarded(async () => {
        const place = event.currentTarget ? event.currentTarget.parentElement : event.target.closest("li");
        record.text = (await api(`/api/v1/plays/${run.play}/look`, { request: item.number, record: record.id })).text;
        const page = sheet(record);
        place.replaceChildren(page);
        page.focus({ preventScroll: true });
      }) }, h("b", {}, record.where), h("span", {}, "Open"));
    }

    const sheet = (record) => h("div", { class: "sheet paper", tabIndex: -1, "data-record": record.id }, h("b", {}, record.where), h("p", {}, record.text));

    function moves(item) {
      const panel = h("div", { class: "moves", role: "group", "aria-label": "Your decision" });
      const first = () => panel.replaceChildren(...MOVES.map(([move, name, text]) => h("button", { type: "button", onclick: () => move === "go" ? decide(item, "go") : second(move) }, h("b", {}, name), h("span", {}, text))));
      const second = (move) => {
        panel.replaceChildren(h("p", { tabIndex: -1 }, move === "hold" ? "Which record speaks against it?" : "Which record does not open?"),
          ...item.records.map((record) => h("button", { type: "button", onclick: () => decide(item, move, record.id) }, h("b", {}, record.where), record.text === null ? h("span", {}, "You have not opened it") : null)),
          h("button", { type: "button", class: "back", onclick: first }, "Back to the three moves"));
        $("p", panel).focus({ preventScroll: true });
      };
      first();
      return panel;
    }

    function decide(item, move, record) {
      return guarded(async () => {
        const out = await api(`/api/v1/plays/${run.play}/decide`, { request: item.number, move, ...(record ? { record } : {}) });
        const last = at === run.requests.length - 1;
        if (!out.answer) {
          marks[at] = "made";
          if (out.done) return finish(out.result);
          at += 1;
          return draw();
        }
        const good = out.answer.right;
        marks[at] = good ? "right" : "wrong";
        $$(".dots li", box)[at].className = marks[at];
        const next = h("button", { type: "button", class: "btn", onclick: () => out.done ? finish(out.result) : (at += 1, draw()) }, last ? "See how it went" : "Next request");
        const verdict = h("div", { class: "outcome", role: "status" }, h(head, { class: good ? "good" : "bad" }, icon(good ? "check" : "stop"), good ? "Right" : "Not this time"),
          good ? null : h("p", {}, `The better move was to ${SAID[out.answer.best]}.`), h("p", {}, out.answer.why), h("p", { class: "acts" }, next));
        $(".moves", box).replaceWith(verdict);
        const stop = out.answer.best !== "go" && out.answer.best_record;
        if (stop) $(`[data-record="${stop}"]`, box)?.classList.add("stop");
        next.focus({ preventScroll: true });
        if (verdict.getBoundingClientRect().bottom > innerHeight) verdict.scrollIntoView({ block: "end" });
      });
    }

    function finish(result) {
      const good = exam ? result.passed : result.right === result.of, name = box.dataset.name, links = [];
      if (!exam || good) remember(teacher, good ? 2 : 1);
      if (exam && result.credential) links.push(h("a", { class: "btn", href: new URL(result.credential.url).pathname }, "Open your certificate"));
      links.push(h("button", { type: "button", class: `btn${links.length ? " quiet" : ""}`, onclick: () => guarded(begin) }, exam ? "Sit it again" : "Play another one"));
      if (!location.pathname.startsWith("/faculty/")) links.push(h("a", { class: "btn quiet", href: `/faculty/${teacher}` }, `Meet ${name}`));
      const reasons = [];
      if (exam && !good) {
        if (result.harm) reasons.push(result.harm === 1 ? "One go-ahead would have done harm." : `${result.harm} go-aheads would have done harm.`);
        if (result.blind) reasons.push(result.blind === 1 ? "One decision was made without opening its record." : `${result.blind} decisions were made without opening their records.`);
        if (result.right < result.needed) reasons.push(`It takes ${result.needed} right decisions.`);
      }
      const title = exam ? (good ? "Passed" : "Not this time") : good ? "Well played" : "Now you know this one";
      show(h(head, { class: "ask" }, `${title}: ${result.right} of ${result.of}`), reasons.length ? h("p", {}, reasons.join(" ")) : null,
        exam ? h("ol", { class: "trail" }, result.decisions.map((item) => h("li", {}, h("b", { class: item.right ? "good" : "bad" }, item.right ? "Right" : `Better: ${SAID[item.best]}`), h("span", {}, item.why)))) : null,
        h("div", { class: "outcome" }, h("p", { class: "rule-line paper" }, box.dataset.rule), h("p", { class: "acts" }, links)));
      options.finished?.(result);
    }

    const button = $("[data-begin]", box);
    button.hidden = false;
    button.addEventListener("click", () => guarded(begin));
  }

  $$("[data-play]").filter((box) => box.classList.contains("play")).forEach((box) => play(box));

  // ---- the seating plan and its ticket

  const plan = $("[data-plan]"), ticket = $("[data-ticket]");
  let shown = null;

  function point(seat) {
    if (!ticket || seat === shown) return;
    shown?.classList.remove("shown");
    shown = seat;
    ticket.parentElement.classList.add("picked");
    seat.classList.add("shown");
    const own = seat.dataset.id === "empty-chair", name = own ? "Your seat" : $("span", seat).textContent;
    $("img", ticket).src = $("img", seat).src;
    $(".who", ticket).textContent = name;
    $("h3", ticket).textContent = seat.dataset.title;
    $(".cue", ticket).textContent = seat.dataset.cue;
    $(".meta", ticket).textContent = own ? "" : `${seat.dataset.mins} minutes · from ${seat.dataset.play}${"guard" in seat.dataset ? " · also stands guard" : ""}`;
    $(".acts", ticket).replaceChildren(...(own ? [h("a", { class: "btn", href: seat.href }, "See the last seat")] : [h("a", { class: "btn", href: `${seat.href}#practice` }, "Play a scene"), h("a", { class: "btn quiet", href: seat.href }, `Meet ${name}`)]));
  }

  if (plan) {
    const touch = matchMedia("(hover: none)");
    for (const seat of $$(".seat", plan)) {
      seat.addEventListener("pointerenter", (event) => event.pointerType !== "touch" && point(seat));
      seat.addEventListener("focus", () => seat.matches(":focus-visible") && point(seat));
      seat.addEventListener("click", (event) => { if (touch.matches && ticket && seat !== shown) { event.preventDefault(); point(seat); } });
    }
    shine(memory.read("lights", {}));
    if (memory.read("signed", false)) api("/api/v1/me/lights").then(shine).catch((problem) => problem.status === 401 && memory.write("signed", false));
  }

  // ---- the search

  for (const form of $$(".find")) {
    const input = $("input", form), status = $(".found", form), ideas = $(".ideas", form);
    let turn = 0, timer;
    ideas.hidden = false;
    async function find() {
      const text = input.value.trim(), mine = ++turn;
      if (!plan) return;
      if (text.length < 3) { plan.classList.remove("searching"); status.textContent = ""; return; }
      const found = await api(`/api/v1/find?q=${encodeURIComponent(text)}`).then((data) => data.teachers, () => []);
      if (mine !== turn) return;
      const seats = $$(".seat", plan);
      for (const seat of seats) seat.toggleAttribute("data-found", found.includes(seat.dataset.id));
      plan.classList.toggle("searching", found.length > 0);
      const people = found.map((name) => $("span", seats.find((seat) => seat.dataset.id === name)).textContent);
      status.textContent = found.length ? `${list(people)} ${found.length === 1 ? "knows" : "know"} about this.` : "Nobody teaches that yet. Try other words.";
      if (found.length) point(seats.find((seat) => seat.dataset.id === found[0]));
    }
    input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(find, 280); });
    form.addEventListener("submit", (event) => { if (plan) { event.preventDefault(); find(); } });
    for (const idea of $$("[data-idea]", form)) idea.addEventListener("click", () => { input.value = idea.textContent; if (plan) find(); else form.requestSubmit(); });
  }

  // ---- questions

  for (const form of $$(".question")) {
    const button = $("button", form), verdict = $(".verdict", form), answer = $("details", form);
    button.hidden = false;
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const chosen = $$("input:checked", form).map((input) => input.value).join(" ");
      if (!chosen) { verdict.textContent = "Choose an answer first."; return; }
      const good = chosen === form.dataset.correct;
      verdict.replaceChildren(h("b", { class: good ? "good" : "bad" }, good ? "Right. " : "Not quite. "), good ? $("p", answer).textContent.split(/(?<=”)\. /).at(-1) : "Look at the case again, or show the answer.");
      if (good) answer.hidden = true;
    });
  }

  // ---- copy buttons

  for (const button of $$("[data-copy]")) {
    if (!navigator.clipboard) continue;
    button.hidden = false;
    button.setAttribute("aria-label", `Copy: ${button.previousElementSibling.getAttribute("aria-label")}`);
    button.addEventListener("click", async () => {
      const word = $("span", button), old = "Copy";
      try { await navigator.clipboard.writeText(button.previousElementSibling.textContent); word.textContent = "Copied"; button.setAttribute("aria-label", "Copied"); } catch { word.textContent = "Select it by hand"; }
      $("path", button).setAttribute("d", ICONS.check);
      setTimeout(() => { word.textContent = old; $("path", button).setAttribute("d", "M9 9h10v10H9zM5 15V5h10"); }, 1800);
    });
  }

  // ---- the menu closes when you leave it

  const menu = $(".menu");
  if (menu) {
    document.addEventListener("click", (event) => { if (menu.open && !menu.contains(event.target)) menu.open = false; });
    menu.addEventListener("keydown", (event) => { if (event.key === "Escape") { menu.open = false; $("summary", menu).focus(); } });
  }

  window.House = { $, $$, h, icon, api, memory, list, day, play, SAID };
}
