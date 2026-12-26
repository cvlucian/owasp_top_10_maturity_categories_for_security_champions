"use strict";
/* Securi Fu · what every page needs: living faces, the profile card, the search, the scenes and copy buttons. */
{
  const $ = (query, root = document) => root.querySelector(query);
  const $$ = (query, root = document) => [...root.querySelectorAll(query)];
  const ICONS = {
    check: "m5 12.5 4.5 4.5L19 7.5", stop: "M12 7v6m0 3.6v.1M12 3.5l9 16H3z", shut: "M6 6l12 12M18 6 6 18", pause: "M9 6v12M15 6v12", play: "M8 5.5v13l10-6.5z", again: "M5 12a7 7 0 1 0 2.2-5.1M5 4v4h4",
    voice: "M4 9.5v5h3.5L12 18.5v-13L7.5 9.5zM15.5 9a4 4 0 0 1 0 6M18 6.5a7.6 7.6 0 0 1 0 11", talk: "M4 5h16v11H11l-5 4v-4H4z", go: "M5 12h14m-6-6 6 6-6 6",
  };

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

  const PROGRAMS = { c: "C", cpp: "C++", csharp: "C#", go: "Go", java: "Java", javascript: "JavaScript", kotlin: "Kotlin", php: "PHP", python: "Python", rust: "Rust", sql: "SQL", swift: "Swift", typescript: "TypeScript", yaml: "YAML" };

  /** A few lines of a program to look at. When `old` is there, the lines that have changed stand out. */
  function program(text, lang, old = null) {
    const before = old?.split("\n").map((line) => line.trim()), name = PROGRAMS[lang] || lang;
    return h("figure", { class: `program${old ? " better" : ""}` }, h("figcaption", {}, old ? `Better, in ${name}` : name),
      h("pre", { tabIndex: 0 }, h("code", {}, text.split("\n").map((line) => h("span", { class: before && line.trim() && !before.includes(line.trim()) ? "new" : null }, line || " ")))));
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

  // ---- faces that live: their eyes follow the pointer, they blink, they sleep and they speak

  const calm = matchMedia("(prefers-reduced-motion: reduce)"), living = new Map();
  let aim = null, due = false;
  const watch = new IntersectionObserver((entries) => {
    for (const { target, isIntersecting } of entries) if (living.has(target)) living.get(target).seen = isIntersecting;
    look();
  }, { rootMargin: "60px" });

  /** Give life to every face inside a part of the page. */
  function enliven(root = document) {
    for (const node of [...(root.matches?.("[data-alive]") ? [root] : []), ...$$("[data-alive]", root)]) {
      if (living.has(node)) continue;
      const picture = $("img", node);
      if (picture && !picture.complete) {  // No eyes without a head while the picture is on its way.
        node.classList.add("unpainted");
        picture.addEventListener("load", () => node.classList.remove("unpainted"), { once: true });
      }
      living.set(node, { pupils: $$(".pupil", node).map((pupil) => [pupil, ...pupil.dataset.room.split(" ").map(Number)]), seen: false });
      watch.observe(node);
    }
  }

  function look() {
    if (due || !aim) return;
    due = true;
    requestAnimationFrame(() => {
      due = false;
      for (const [node, one] of living) {
        if (!node.isConnected) { living.delete(node); watch.unobserve(node); continue; }
        if (!one.seen) continue;
        const box = node.getBoundingClientRect(), x = aim.x - box.left - box.width / 2, y = aim.y - box.top - box.height * (box.height > box.width * 1.2 ? 0.22 : 0.42), far = Math.hypot(x, y) || 1, pull = Math.min(1, far / (box.width * 0.9));
        turn(one, x / far * pull, y / far * pull);
      }
    });
  }

  const turn = (one, x, y) => { for (const [pupil, wide, high] of one.pupils) pupil.style.transform = `translate(${(x * wide).toFixed(2)}px,${(y * high).toFixed(2)}px)`; };

  function blink(node) {
    node.classList.add("blink");
    setTimeout(() => node.classList.remove("blink"), 130);
  }

  document.addEventListener("pointermove", (event) => { if (event.pointerType !== "touch") { aim = { x: event.clientX, y: event.clientY }; look(); } }, { passive: true });
  document.addEventListener("pointerdown", (event) => { aim = { x: event.clientX, y: event.clientY }; look(); }, { passive: true });
  document.addEventListener("scroll", look, { passive: true });
  if (!calm.matches) {
    setInterval(() => {
      if (document.hidden) return;
      const seen = [...living].filter(([, one]) => one.seen);
      for (const [node, one] of seen) {
        if (Math.random() < 0.055) blink(node);
        if ((!aim || matchMedia("(hover: none)").matches) && Math.random() < 0.09) turn(one, Math.random() * 1.6 - 0.8, Math.random() - 0.45);  // Without a pointer they look around.
      }
    }, 300);
  }

  /** The shape of a mouth: closed with a smile, or open by some amount. */
  function lips(mouth, open = 0, smile = 0.95) {
    const [x, y, w] = mouth.dataset.at.split(" ").map(Number), s = w * (1 - 0.22 * open), n = (value) => value.toFixed(2);
    mouth.classList.toggle("open", open > 0.05);
    mouth.setAttribute("d", open > 0.05 ? `M${n(x - s)} ${n(y)}Q${n(x)} ${n(y + w * 0.25)} ${n(x + s)} ${n(y)}Q${n(x)} ${n(y + w * (0.8 + 1.5 * open))} ${n(x - s)} ${n(y)}Z` : `M${n(x - w)} ${n(y)}Q${n(x)} ${n(y + w * smile)} ${n(x + w)} ${n(y)}`);
  }

  /** Move the mouth until the returned function is called. */
  function speak(node) {
    const mouths = $$(".mouth", node);
    if (calm.matches || !mouths.length) return () => {};
    const beat = setInterval(() => { const mouth = mouths[Math.floor(Date.now() / 1900) % mouths.length]; for (const one of mouths) lips(one, one === mouth ? 0.15 + Math.random() * 0.8 : 0); }, 95);
    return () => { clearInterval(beat); for (const mouth of mouths) lips(mouth); };
  }

  /** A short show of feeling: glad jumps, sorry looks down. */
  function feel(node, mood) {
    if (!node) return;
    node.classList.remove("glad", "sorry");
    void node.offsetWidth;
    node.classList.add(mood);
    if (mood === "sorry") for (const mouth of $$(".mouth", node)) { lips(mouth, 0, -0.5); setTimeout(() => lips(mouth), 1600); }
    setTimeout(() => node.classList.remove(mood), 1600);
  }

  enliven();

  // ---- the lights: who has already trained with whom

  function shine(lights) {
    for (const seat of $$("[data-card]")) {
      const level = lights[seat.dataset.card];
      if (!level) continue;
      seat.dataset.light = level;
      const line = $(".meta", seat);
      if (line && level > 1 && !$(".done", line)) line.append(" · ", h("span", { class: "done" }, level > 2 ? "certified" : "done"));
    }
  }

  /** The title of a lesson inside a sentence. "AI-DLC" keeps its capitals. */
  const inside = (title) => (/^(?:[A-Z][a-z]|A )/.test(title) && !/^Kubernetes/.test(title) ? title[0].toLowerCase() + title.slice(1) : title);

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
      await options.before?.();
      const mine = org || (memory.read("signed", false) ? memory.read("org", null) : null), ask = { teacher, kind };
      try { run = await api("/api/v1/plays", mine ? { ...ask, org: mine } : ask); } catch (problem) {
        if (exam || !mine || ![401, 403, 404].includes(problem.status)) throw problem;
        memory.write("signed", false);  // The session is over. Practice goes on without a chair.
        run = await api("/api/v1/plays", ask);
      }
      at = 0; marks = run.requests.map(() => "");
      draw();
    }

    /** An exam needs a chair. Returns the organisation, or shows what is missing. Whoever has more than one house is asked, because the people who manage it see the result. */
    async function whoSits() {
      const needs = box.dataset.needs || "";
      let me;
      try { me = await api("/api/v1/me"); } catch (problem) {
        if (problem.status !== 401) throw problem;
        memory.write("next", `/faculty/${teacher}#exam`);
        return show(h(head, {}, "An exam needs a name"), h("p", {}, "Your certificate has to belong to somebody. Sign in with a link by email. There is no password."), h("p", {}, needs), h("p", { class: "acts" }, h("a", { class: "btn", href: "/app" }, "Sign in"), again("Not now")));
      }
      const open = me.orgs.filter((item) => item.exams), shut = me.orgs.filter((item) => !item.exams);
      if (!open.length) return show(h(head, {}, "Your chair has no exams yet"), h("p", {}, needs), h("p", {}, "Practice stays free, as often as you like. An exam adds a signed certificate that others can check."), h("p", { class: "acts" }, h("a", { class: "btn", href: "/plans" }, "See the plans"), again("Back")));
      if (me.orgs.length === 1) return open[0].id;
      return new Promise((choose) => show(h(head, {}, "Which chair do you take?"), h("p", {}, "The result and the certificate belong to this chair. The people who manage it can see them."),
        h("p", { class: "acts" }, open.map((item) => h("button", { type: "button", class: "btn", onclick: () => choose(item.id) }, item.name)), again("Not now", () => choose(null))),
        shut.length ? h("p", { class: "meta" }, `${list(shut.map((item) => item.name))} ${shut.length === 1 ? "has" : "have"} no exams in the plan of today. `, h("a", { href: "/plans" }, "See the plans")) : null));
    }

    const again = (text, before) => h("button", { type: "button", class: "btn quiet", onclick: () => { before?.(); box.replaceChildren(idle); $("[data-begin]", idle).focus(); } }, text);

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

    const trail = (result) => h("ol", { class: "trail" }, result.decisions.map((item) => h("li", {}, h("b", { class: item.right ? "good" : "bad" }, item.right ? "Right" : `Better: ${SAID[item.best]}`), h("span", {}, item.why))));

    /** The best moment of the house: the teacher, a farewell and the certificate, all at once. */
    async function applause(result) {
      const path = new URL(result.credential.url).pathname, page = await part(path, "main").catch(() => null), award = page && $(".award", page);
      if (!award) return false;
      const linked = $('a[href^="https://www.linkedin.com/"]', page), title = $("h1", award), figure = $(".figure", award);
      const words = h(head, { class: "won" }, h("span", {}, "You"), ...[...title.childNodes].slice(1));  // The public page keeps the name to itself. Here it is you.
      title.replaceWith(words);
      if (result.says) figure.before(h("p", { class: "word says" }, result.says));
      award.append(h("span", { class: "stamp", "aria-hidden": "true" }, icon("check"), "Passed"));
      if (linked) linked.className = "btn quiet";
      show(h("div", { class: "applause" }, award, h("p", { class: "acts" }, h("a", { class: "btn", href: path }, "Open your certificate"), linked, h("a", { class: "btn quiet", href: "/app" }, "What is next")),
        h("details", {}, h("summary", {}, `Your six decisions, ${result.right} of them right`), trail(result), h("p", {}, h("button", { type: "button", class: "btn quiet", onclick: () => guarded(begin) }, "Sit it again")))));
      box.scrollIntoView({ block: box.offsetHeight > innerHeight - 100 ? "start" : "center", behavior: calm.matches ? "auto" : "smooth" });
      enliven(box);
      feel(figure, "glad");
      window.House.flowers?.($(".applause", box));
      return true;
    }

    async function finish(result) {
      const good = exam ? result.passed : result.right === result.of, name = box.dataset.name, links = [];
      if (!exam || good) remember(teacher, exam ? 3 : good ? 2 : 1);
      if (exam && good && result.credential && await applause(result)) return options.finished?.(result, run.play);
      if (exam && result.credential) links.push(h("a", { class: "btn", href: new URL(result.credential.url).pathname }, "Open your certificate"));
      if (exam && !good && $(`[data-talk-to="${teacher}"]`)) links.push(h("a", { class: "btn", href: "#talk", onclick: (event) => { event.preventDefault(); $(`[data-talk-to="${teacher}"]`).click(); } }, `Talk to ${name} again`));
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
        exam ? trail(result) : null,
        h("div", { class: "outcome" }, h("p", { class: "rule-line paper" }, box.dataset.rule), h("p", { class: "acts" }, links)));
      options.finished?.(result, run.play);
    }

    const button = $("[data-begin]", box);
    button.hidden = false;
    button.addEventListener("click", () => guarded(begin));
  }

  // On the page of a teacher, practice is a part of the training. talk.js knows the training.
  $$("[data-play]").filter((box) => box.classList.contains("play")).forEach((box) => play(box, box.dataset.kind === "practice" ? { before: () => window.House.rehearse?.(), finished: (result, number) => window.House.practised?.(number) } : {}));

  // ---- the audience: rows that take a nap, and faces that open a profile card

  const crowd = $("[data-crowd]");

  /** Only these stay awake. Without a list everybody does. */
  function wake(chosen) {
    for (const seat of $$("a", crowd)) {
      const awake = !chosen || chosen(seat);
      $("[data-alive]", seat).classList.toggle("asleep", !awake);
      seat.classList.toggle("naps", !awake);
    }
  }

  const only = $("[data-filter]");
  if (only) {
    const chips = $$(".chip", only), lists = $$(".rowlist");
    only.hidden = false;
    for (const chip of chips) {
      chip.addEventListener("click", () => {
        const wanted = chip.dataset.only;
        for (const other of chips) other.setAttribute("aria-pressed", String(other === chip));
        for (const one of lists) one.hidden = Boolean(wanted) && one.id !== wanted;
        wake(wanted ? (seat) => seat.dataset.row === wanted : null);
      });
    }
  }

  /** A link to a route opens it, and does not only jump to it. */
  const unfold = () => { const target = document.getElementById(location.hash.slice(1)); if (target?.matches("details")) target.open = true; };
  addEventListener("hashchange", unfold);
  document.addEventListener("click", (event) => { if (event.target.closest?.("a")?.hash === location.hash) unfold(); });
  unfold();
  if ($("[data-card]")) {
    shine(memory.read("lights", {}));
    if (memory.read("signed", false)) api("/api/v1/me/lights").then(shine).catch((problem) => problem.status === 401 && memory.write("signed", false));
  }

  /** A part of a page that our own server has made. Scripts in it do not run. */
  async function part(path, query) {
    const answer = await fetch(path).catch(() => null);
    if (!answer?.ok) throw new Problem("That did not load. Try again in a moment.", answer?.status || 0);
    return document.adoptNode($(query, new DOMParser().parseFromString(await answer.text(), "text/html")));
  }

  const cards = new Map();
  const card = (teacher) => {
    if (!cards.has(teacher)) cards.set(teacher, part(`/faculty/${teacher}/card`, ".profile").catch((problem) => { cards.delete(teacher); throw problem; }));
    return cards.get(teacher).then((node) => node.cloneNode(true));
  };

  /** Open a profile card on top of the page. */
  async function show(teacher) {
    const profile = await card(teacher), box = h("dialog", { class: "card-of", "aria-labelledby": `who-${teacher}` });
    const shut = h("button", { type: "button", class: "round shut", "aria-label": "Close", onclick: () => box.close() }, icon("shut"));
    box.append(shut, profile);
    box.addEventListener("click", (event) => { if (event.target === box) box.close(); });
    box.addEventListener("close", () => box.remove());
    $("[data-talk-to]", box).addEventListener("click", (event) => { if (window.House.meet) { event.preventDefault(); box.close(); window.House.meet(teacher); } });
    document.body.append(box);
    box.showModal();
    $("h2", box)?.focus();
    enliven(box);
  }

  document.addEventListener("click", (event) => {
    const link = event.target.closest?.("[data-card]");
    if (!link || event.metaKey || event.ctrlKey || event.shiftKey || event.button) return;
    event.preventDefault();
    show(link.dataset.card).catch(() => location.assign(link.href));
  });

  // ---- the search

  for (const form of $$(".find")) {
    const input = $("input", form), status = $("[role=status]", form), ideas = $(".ideas", form);
    let round = 0, timer;
    ideas.hidden = false;
    /** The answer stands right below the field. When it does not come, the page of all teachers answers without a script. */
    async function find(asked) {
      const text = input.value.trim(), mine = ++round;
      clearTimeout(timer);
      if (text.length < 2) { $(".answers", form)?.remove(); status.textContent = ""; return; }
      const found = await part(`/find?q=${encodeURIComponent(text)}`, ".answers").catch(() => null);
      if (mine !== round) return;
      if (!found) { form.submit(); return; }
      $(".answers", form)?.remove();
      form.append(found);
      enliven(found);
      status.textContent = $("p", found).textContent;
      if (asked && found.getBoundingClientRect().top > innerHeight * 0.7) form.scrollIntoView({ block: "start", behavior: calm.matches ? "auto" : "smooth" });  // On a phone the answer would stand below the screen.
      form.dispatchEvent(new CustomEvent("found"));
    }
    form.addEventListener("submit", (event) => { event.preventDefault(); find(true); });
    if ("live" in form.dataset) input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(() => find(false), 320); });
    for (const idea of $$("[data-idea]", form)) idea.addEventListener("click", () => { input.value = idea.textContent; form.requestSubmit(); });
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

  // ---- connecting: one tab for each client, for the whole house or for one teacher

  for (const box of $$("[data-connect]")) {
    const tabs = $$("[role=tab]", box), along = $("[data-along]", box), site = box.dataset.connect, panels = $$(".way", box);
    const open = (tab, focus) => {
      for (const one of tabs) { one.setAttribute("aria-selected", String(one === tab)); one.tabIndex = one === tab ? 0 : -1; }
      for (const panel of panels) panel.hidden = panel.id !== tab.getAttribute("aria-controls");
      if (focus) tab.focus();
    };
    $("[role=tablist]", box).hidden = along.parentElement.hidden = false;
    for (const panel of panels) { panel.setAttribute("role", "tabpanel"); panel.setAttribute("aria-labelledby", panel.id.replace("way", "tab")); }
    tabs.forEach((tab, n) => {
      tab.addEventListener("click", () => open(tab));
      tab.addEventListener("keydown", (event) => { const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key]; if (step) { event.preventDefault(); open(tabs.at((n + step) % tabs.length), true); } });
    });
    const texts = $$("code", box).map((node) => [node, node.textContent]), deep = $("[data-deep]", box), names = Object.fromEntries([...along.options].map((option) => [option.value, option.dataset.who]));
    const choose = () => {
      const who = along.value, address = `${site}/mcp${who && `/${who}`}`, name = who ? names[who] : "Malvolio";
      for (const [node, text] of texts) node.textContent = who && text.includes(`${site}/mcp`) ? text.replaceAll(`${site}/mcp`, address).replace(/securi-fu(?=["\s])/g, `securi-fu-${who}`) : text;
      for (const node of $$("[data-name]", box)) node.textContent = name;
      deep.href = `cursor://anysphere.cursor-deeplink/mcp/install?name=${encodeURIComponent(who ? `${name} · Securi Fu` : "Securi Fu")}&config=${encodeURIComponent(btoa(JSON.stringify({ url: address })))}`;
    };
    along.addEventListener("change", choose);
    const wished = new URLSearchParams(location.search).get("teacher");
    if (wished in names) { along.value = wished; choose(); }
    open(tabs.find((tab) => location.hash === `#${tab.id.slice(4)}`) || tabs[0]);
  }

  // ---- what a team costs

  for (const box of $$("[data-reckon]")) {
    const { full: wide, staff: small, base, least, agents, one } = JSON.parse(box.dataset.reckon), numbers = { full: $("#full", box), staff: $("#staff", box) };
    const pounds = (value) => `£${value.toLocaleString("en-GB", { minimumFractionDigits: value % 1 ? 2 : 0, maximumFractionDigits: 2 })}`;
    const yearly = (list, people) => list.reduce((sum, step, n) => sum + Math.max(0, Math.min(people, (list[n + 1]?.from ?? Infinity) - 1) - step.from + 1) * step.price * 12, 0);
    function count() {
      const full = Math.min(5000, Math.max(0, Math.round(Number(numbers.full.value)) || 0)), staff = Math.min(5000, Math.max(0, Math.round(Number(numbers.staff.value)) || 0));
      const people = Math.max(1, full + staff), alone = people < least, paid = alone ? people * one : yearly(wide, Math.max(1, full)) + yearly(small, full ? staff : staff - 1);
      $("[data-cost]", box).textContent = pounds(paid);
      $("[data-says]", box).textContent = alone ? `a year for ${people === 1 ? "you and 3 AI agents" : `${people} people with 3 AI agents each`}, with Individual. Business starts at ${least} people.`
        : `a year for ${people.toLocaleString("en-GB")} people and ${(Math.max(1, full) * agents).toLocaleString("en-GB")} AI agents, with Business. That is ${pounds(Math.round(paid / people / 12 * 100) / 100)} a month for each person.${full ? "" : " One of you needs a full chair and looks after the house."}`;
      $("[data-more]", box).textContent = people >= 100 ? `With your own sign-in, your own installation and a teacher of your own: ${pounds(paid + base)} a year.` : "";
    }
    for (const slide of $$("[data-slide]", box)) {
      const number = numbers[slide.dataset.slide];
      slide.hidden = false;
      slide.addEventListener("input", () => { number.value = slide.value; count(); });
      number.addEventListener("input", () => { slide.value = number.value; count(); });
    }
  }

  // ---- one mail when the plans open

  for (const form of $$("[data-opening]")) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const status = $(".status", form), button = $("button", form);
      button.disabled = true;
      try {
        const out = await api("/api/v1/login", { email: form.elements.email.value.trim(), tell: true });
        status.replaceChildren("Open the link that we have sent you. Then you are on the list.", ...(out.link ? [" ", h("a", { class: "btn quiet", href: out.link }, "Open it here")] : []));
      } catch (problem) { status.textContent = problem.message; button.disabled = false; }
    });
  }

  // ---- the frame: a line under the header, the right word on the door, and news from the staff room

  const edge = () => document.documentElement.classList.toggle("scrolled", scrollY > 8);
  document.addEventListener("scroll", edge, { passive: true });
  edge();
  if (memory.read("signed", false)) for (const door of $$("[data-mine]")) door.textContent = "My house";

  for (const wire of $$(".wire")) {
    const lines = $$(".diary li", wire), hold = $("[data-hold]", wire);
    if (lines.length < 2) continue;
    let at = 0, held = calm.matches;
    const say = () => lines.forEach((line, n) => { line.classList.toggle("now", n === at); line.inert = n !== at; });
    const label = () => { hold.replaceChildren(icon(held ? "play" : "pause")); hold.setAttribute("aria-label", held ? "Go on with the news" : "Stop the news"); };
    $(".diary", wire).classList.add("turns");
    hold.hidden = false;
    hold.addEventListener("click", () => { held = !held; label(); });
    say(), label();
    setInterval(() => { if (!held && !document.hidden && !wire.matches(":hover,:focus-within")) { at = (at + 1) % lines.length; say(); } }, 5200);
  }

  window.House = { $, $$, h, icon, program, api, memory, list, day, inside, play, SAID, enliven, speak, feel, blink, calm, card, show, wake, remember, part, Problem };
}
