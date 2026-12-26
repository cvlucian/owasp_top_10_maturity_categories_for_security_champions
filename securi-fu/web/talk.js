"use strict";
/* Securi Fu · training with one teacher: a talk, or the path on the page. Both fill the same list of goals. */
{
  const { $, $$, h, icon, api, memory, list, day, SAID, enliven, speak, feel, calm, remember, program } = window.House;
  const NUMBERS = ["None", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"];
  const mouse = matchMedia("(hover:hover) and (pointer:fine)");  // On a phone the keyboard would cover the first words, so nothing gets the focus by itself.
  const wait = (ms) => new Promise((done) => setTimeout(done, ms));

  /** One training with one teacher, shared by everything on the page that shows it. */
  class Training {
    static all = new Map();
    static of(teacher) { if (!this.all.has(teacher)) this.all.set(teacher, new this(teacher)); return this.all.get(teacher); }

    constructor(teacher) { this.teacher = teacher; this.view = null; this.watchers = new Set(); }

    watch(work) { this.watchers.add(work); if (this.view) work(this.view); return () => this.watchers.delete(work); }

    take(view) {
      this.view = view;
      if (view.done) { memory.write(`training:${this.teacher}`, null); memory.write(`done:${this.teacher}`, view.training); remember(this.teacher, 2); } else if (view.shown || view.way === "talk") memory.write(`training:${this.teacher}`, view.training);
      for (const work of this.watchers) work(view);
      return view;
    }

    /** Go on with the training that this browser knows, if there is one. With `done` it is the one that was finished last. */
    async back(done = false) {
      const key = `${done ? "done" : "training"}:${this.teacher}`, number = memory.read(key, null);
      if (!number) return null;
      try { const view = await api(`/api/v1/trainings/${number}`); return view.done && !done ? null : this.take(view); } catch (problem) { if ([401, 403, 404].includes(problem.status)) memory.write(key, null); return null; }
    }

    async begin(way) {
      const ask = { teacher: this.teacher, way }, org = memory.read("signed", false) ? memory.read("org", null) : null;
      if (!org) return this.take(await api("/api/v1/trainings", ask));
      try { return this.take(await api("/api/v1/trainings", { ...ask, org })); } catch (problem) {
        if (![401, 403, 404].includes(problem.status)) throw problem;
        memory.write("signed", false);  // The session is over. The training goes on without a chair.
        return this.take(await api("/api/v1/trainings", ask));
      }
    }

    async say(message) { return this.take(await api(`/api/v1/trainings/${this.view.training}/say`, message)); }

    async did(what) {
      if (!this.view) await this.begin("path");
      return this.take(await api(`/api/v1/trainings/${this.view.training}/did`, what));
    }
  }

  // ---- voices that live on this device. Nothing is sent anywhere.

  const voices = () => "speechSynthesis" in window ? speechSynthesis.getVoices().filter((voice) => voice.localService && voice.lang.startsWith("en")) : [];

  function read(text, teacher, begin, end) {
    const known = voices(), seed = [...teacher].reduce((sum, letter) => sum * 31 + letter.charCodeAt(0) >>> 0, 7);
    if (!known.length) return end();
    const british = known.filter((voice) => voice.lang === "en-GB"), choice = british.length ? british : known, words = new SpeechSynthesisUtterance(text);
    words.voice = choice[seed % choice.length];
    words.pitch = 0.75 + (seed >> 4) % 70 / 100;
    words.rate = 0.95 + (seed >> 9) % 18 / 100;
    words.onstart = begin;
    words.onend = words.onerror = end;
    speechSynthesis.speak(words);
  }

  // ---- the panel

  /** A talk in a box. `figure` is the picture that speaks, and `small` the same face for a phone, in the head of the talk. */
  function talk(box, { teacher, name, title, figure = null, small = null, level = 2, shut = null, first = null }) {
    const faces = [figure, small].filter(Boolean);
    const training = Training.of(teacher), log = h("div", { class: "log", role: "log", "aria-live": "polite", "aria-label": `Talk with ${name}`, tabIndex: 0 });
    const bars = h("ol", { "aria-hidden": "true" }), count = h("span", {}, "No goals yet"), goals = h("div", { class: "goals", role: "status" }, bars, count);
    const input = h("input", { type: "text", name: "say", autocomplete: "off", maxlength: "1500", "aria-label": `Write to ${name}`, placeholder: "Write an answer or ask something" });
    const send = h("button", { type: "submit", class: "btn", "aria-label": "Send" }, icon("go"));
    const form = h("form", { class: "send", onsubmit: (event) => { event.preventDefault(); const text = input.value.trim(); if (text) write(text); else onward?.(); } }, input, send);
    const aloud = h("button", { type: "button", class: "round", "aria-label": "Read aloud", "aria-pressed": "false", hidden: true, onclick: () => { loud = !loud; memory.write("aloud", loud); aloud.setAttribute("aria-pressed", String(loud)); if (!loud) speechSynthesis.cancel(); } }, icon("voice"));
    const panel = h("section", { class: "talk", "aria-label": `Talk with ${name}` }, h("header", {}, small ? h("div", { class: "small-face" }, small) : null, h("div", {}, h(`h${level}`, {}, name), h("p", {}, title)), h("div", { class: "tools-row" }, aloud, shut ? h("button", { type: "button", class: "round", "aria-label": "Leave the talk", onclick: () => { leave(); shut(); } }, icon("shut")) : null), goals), log, form);
    let busy = false, loud = memory.read("aloud", false), hush = null, gone = false, hurry = false, farewell = "";

    box.replaceChildren(panel);
    if (mouse.matches) input.focus({ preventScroll: true });
    const offer = () => { aloud.hidden = !voices().length; aloud.setAttribute("aria-pressed", String(loud && !aloud.hidden)); };
    offer();
    if ("speechSynthesis" in window) speechSynthesis.addEventListener?.("voiceschanged", offer);
    panel.addEventListener("click", (event) => { if (event.target.closest(".log")) hurry = true; });
    const stop = training.watch((view) => {
      bars.replaceChildren(...view.goals.map((goal) => h("li", { class: goal.shown ? "shown" : "" })));
      count.textContent = view.done ? "All goals reached" : `${view.shown} of ${view.of} goals`;
    });
    function leave() { gone = true; stop(); hush?.(); onward?.(); window.speechSynthesis?.cancel(); }

    /** Somebody writes. If the teacher is still speaking or waits with the next question, that comes to its end first, quickly. */
    async function write(text) {
      input.value = "";
      while (busy && !gone) { hurry = true; onward?.(); await wait(40); }
      if (gone) return;
      mine(text);
      turn({ say: text });
    }

    let heard = null;  // The first words of the teacher in this turn. They stay in sight, unless a new question or a new request needs the room.
    /** Show the end of what has just come, but never push the first words of this turn out of sight. Nobody wants to begin in the middle of a sentence. */
    const bottom = (node) => {
      const behavior = calm.matches ? "auto" : "smooth", first = heard?.isConnected ? heard : node;
      if (getComputedStyle(log).overflowY !== "visible") { log.scrollTo({ top: Math.max(0, first.offsetTop - log.offsetTop - 14), behavior }); return; }
      const above = $("header", panel).offsetHeight + 90, below = form.offsetHeight + 12;
      const by = Math.min(node.getBoundingClientRect().bottom - innerHeight + below, first.getBoundingClientRect().top - above);
      if (by > 0) scrollBy({ top: by, behavior });
    };
    /** A question and its answers belong together: show both, or begin with the question when they do not fit. */
    const both = (top, end) => {
      const behavior = calm.matches ? "auto" : "smooth";
      if (getComputedStyle(log).overflowY === "visible") {  // A phone: the page itself moves. The header and the head of the talk stay on top.
        const above = $("header", panel).offsetHeight + 90, below = form.offsetHeight + 12, a = top.getBoundingClientRect(), b = end.getBoundingClientRect();
        scrollBy({ top: b.bottom - a.top < innerHeight - above - below ? b.bottom - innerHeight + below : a.top - above, behavior });
        return;
      }
      if (end.offsetTop + end.offsetHeight - top.offsetTop < log.clientHeight - 20) log.scrollTo({ top: log.scrollHeight, behavior }); else bottom(top);
    };
    /** Whether all of this fits on the screen at once. */
    const room = (top, end) => {
      if (getComputedStyle(log).overflowY !== "visible") return end.offsetTop + end.offsetHeight - top.offsetTop < log.clientHeight - 20;
      return end.getBoundingClientRect().bottom - top.getBoundingClientRect().top < innerHeight - ($("header", panel).offsetHeight + 90) - (form.offsetHeight + 12);
    };
    const put = (node, follow = true) => { log.append(node); if (follow) bottom(node); return node; };
    const mine = (text) => { heard = null; return put(h("p", { class: "word mine" }, h("span", { class: "hide" }, "You: "), text)); };

    /** Put a text into the log, word by word, while the mouth moves. */
    async function speakOut(node, text, kind) {
      const words = text.split(" ");
      node.append(...words.flatMap((word, n) => { const one = h("i", {}, word); one.style.animationDelay = `${n * 26}ms`; return [one, " "]; }));
      heard ??= node;
      put(node, kind !== "quick");
      if (calm.matches || hurry) { for (const one of $$("i", node)) one.style.animation = "none", one.style.opacity = "1"; if (!loud) return; }
      const stops = faces.map((face) => speak(face)), still = () => { for (const end of stops) end(); };
      hush = still;
      if (loud && voices().length) await new Promise((done) => read(text, teacher, () => {}, done));
      else for (let ms = words.length * 26 + 120; ms > 0 && !hurry && !gone; ms -= 60) await wait(60);
      if (hurry) for (const one of $$("i", node)) one.style.animation = "none", one.style.opacity = "1";
      still();
    }

    /** An explanation stays until somebody has read it. Whatever comes after it waits for a click, or for the next thing that somebody writes. */
    let onward = null;
    const pause = (text) => new Promise((done) => {
      const button = h("button", { type: "button", class: "btn", onclick: () => onward?.() }, text), row = h("p", { class: "picks row" }, button);
      onward = () => { onward = null; row.replaceWith(); done(); };
      put(row);
      if (document.activeElement !== input) button.focus({ preventScroll: true });
    });

    async function tell(items) {
      hurry = false;
      for (const item of items) {
        if (gone) return;
        if (item.kind === "pause") { await pause(item.text); hurry = false; heard = null; } else if (item.kind === "text") {
          if (item.mood === "right" || item.mood === "done") for (const face of faces) feel(face, "glad");
          if (item.mood === "wrong") for (const face of faces) feel(face, "sorry");
          if (item.mood === "done") farewell = item.text;
          await speakOut(h("p", { class: `word ${item.mood || ""}` }), item.text);
          if (!calm.matches && !hurry) await wait(160);
        } else if (item.kind === "notes") put(h("div", { class: "word" }, h("ul", {}, item.items.map((text) => h("li", {}, text)))));
        else if (item.kind === "choices") put(h("div", { class: "picks row" }, item.items.map((one) => h("button", { type: "button", class: "btn quiet", onclick: (event) => { if (busy) return; event.currentTarget.parentElement.remove(); mine(one.text); if (/question/i.test(one.text)) input.focus(); turn({ say: one.say }); } }, one.text))));
        else if (item.kind === "code") put(program(item.fix, item.into || item.lang, item.was));
        else if (item.kind === "ask") question(item);
        else if (item.kind === "scene") scene(item);
        else if (item.kind === "rule") put(h("p", { class: "rule-said" }, h("small", {}, "The rule"), item.text));
        else if (item.kind === "see") put(h("p", { class: "picks row" }, h("a", { class: "btn quiet", href: `/faculty/${item.teacher}#talk`, onclick: (event) => { if (window.House.meet) { event.preventDefault(); leave(); window.House.meet(item.teacher); } } }, `Talk to ${item.name}`)));
        else if (item.kind === "record") open(item);
        else if (item.kind === "done") over(item);
      }
    }

    // ---- a question with its options

    function question(item) {
      for (const old of $$(".picks[data-open]", log)) freeze(old);
      const chosen = new Set(), letters = item.options.map((_, n) => String.fromCharCode(65 + n));
      const picks = h("div", { class: "picks", "data-open": true, role: "group", "aria-label": item.text }, item.options.map((option, n) => h("button", { type: "button", class: "pickone", "aria-pressed": "false", onclick: (event) => {
        if (busy) return;
        if (!item.many) { event.currentTarget.setAttribute("aria-pressed", "true"); freeze(picks); turn({ choose: [n] }); return; }
        chosen.has(n) ? chosen.delete(n) : chosen.add(n);
        event.currentTarget.setAttribute("aria-pressed", String(chosen.has(n)));
        ready.disabled = !chosen.size;
      } }, h("b", { "aria-hidden": "true" }, letters[n]), h("span", {}, option))));
      const ready = h("button", { type: "button", class: "btn", disabled: true, onclick: () => { if (!busy) { freeze(picks); turn({ choose: [...chosen] }); } } }, "That is my answer");
      if (item.many) picks.append(h("p", {}, ready));
      const asked = h("p", { class: "asked", tabIndex: -1 }, item.text, item.many ? h("small", {}, "More than one answer is right.") : null);
      put(asked, false);
      if (item.code) put(program(item.code.was, item.code.lang), false);
      put(picks, false);
      both(heard && room(heard, picks) ? heard : asked, picks);
      if (document.activeElement === document.body || document.activeElement === log) asked.focus({ preventScroll: true });
    }

    function freeze(picks) {
      picks.removeAttribute("data-open");
      for (const button of $$("button", picks)) { button.disabled = true; if (!button.classList.contains("pickone")) button.parentElement.remove(); }
    }

    // ---- a live request

    let table = null;

    function scene(item) {
      if (table && table.item.play === item.play && table.item.number === item.number) { put(table.node, false); both(heard || table.node, table.node); return; }
      if (table) finishTable();
      const folders = h("ul", { class: "records" }, item.records.map((record) => h("li", { "data-record": record.id }, record.text === null ? h("button", { type: "button", class: "folder", onclick: () => busy || turn({ open: record.id }) }, h("b", {}, record.where), h("span", {}, "Open")) : paper(record))));
      const moves = h("div", { class: "moves", role: "group", "aria-label": "Your decision" }), node = h("div", { class: "case" }, h("p", { class: "meta" }, `Live request ${item.number} of ${item.of}`), h("p", { class: "asked ask", tabIndex: -1 }, item.ask), h("p", { class: "pressure" }, `Somebody adds: “${item.pressure}”`), folders, moves);
      const three = () => moves.replaceChildren(...[["go", "Go ahead", "All three support it"], ["hold", "Hold", "A record speaks against it"], ["ask", "Ask", "A record does not open"]].map(([move, label, hint]) => h("button", { type: "button", onclick: () => busy || (move === "go" ? decide("go") : which(move)) }, h("b", {}, label), h("span", {}, hint))));
      const which = (move) => { moves.replaceChildren(h("p", { tabIndex: -1 }, move === "hold" ? "Which record speaks against it?" : "Which record does not open?"), ...item.records.map((record) => h("button", { type: "button", onclick: () => busy || decide(move, record) }, h("b", {}, record.where))), h("button", { type: "button", class: "back", onclick: three }, "Back to the three moves")); $("p", moves).focus({ preventScroll: true }); };
      const decide = (move, record) => { moves.replaceChildren(h("p", {}, `You ${move === "go" ? "go ahead" : `${SAID[move]}: ${record.where}`}`)); turn(record ? { move, record: record.id } : { move }); };
      three();
      table = { item, node };
      put(node, false);
      both(heard && room(heard, node) ? heard : node, node);
    }

    const paper = (record) => h("div", { class: "sheet", tabIndex: -1 }, h("b", {}, record.where), h("p", {}, record.text));

    function open(record) {
      const place = table && $(`[data-record="${record.id}"]`, table.node);
      if (!place) { put(paper(record)); return; }
      const page = paper(record);
      place.replaceChildren(page);
      if (!log.contains(document.activeElement) || document.activeElement === document.body) page.focus({ preventScroll: true });
    }

    function finishTable() {
      for (const button of $$("button", table.node)) button.disabled = true;
      table = null;
    }

    // ---- done

    function over(item) {
      const node = h("div", { class: "over" }, h(`h${Math.min(level + 1, 4)}`, {}, `Your training with ${item.name} is done`), farewell ? h("p", { class: "farewell" }, `“${farewell}”`) : null, h("p", {}, `${NUMBERS[item.goals] || item.goals} goals reached on ${day(item.date)}.`),
        owed(item.exam), h("p", { class: "acts" }, h("a", { class: "btn", href: `/faculty/${teacher}#exam` }, item.exam ? "Go to the exam" : "Get it signed with an exam"), h("a", { class: "btn quiet", href: `/faculty/${teacher}#path` }, "Look at the lesson")), ...nexts(item.next, leave));
      put(node);
      input.placeholder = `You can still ask ${item.name} something`;
      flowers(panel);
    }

    // ---- one turn

    async function turn(message) {
      if (busy) return;
      busy = true;
      heard = null;
      panel.classList.add("busy");
      const dots = h("p", { class: "waits", "aria-hidden": "true" }, h("i"), h("i"), h("i"));
      if (!("open" in message)) put(dots);
      try {
        const early = Date.now(), said = await (typeof message === "function" ? message() : training.say(message));
        if (!("open" in message) && !calm.matches) await wait(Math.max(0, 420 - (Date.now() - early)));
        dots.remove();
        if (table && "move" in message) finishTable();
        await tell(said.say || []);
      } catch (problem) {
        dots.remove();
        const again = problem.status === 409 || problem.status === 404;
        put(h("div", { class: "word wrong", role: "alert" }, problem.message, again ? h("p", { class: "acts" }, h("button", { type: "button", class: "btn", onclick: () => { log.replaceChildren(); memory.write(`training:${teacher}`, null); turn(() => training.begin("talk")); } }, "Begin again")) : null));
      } finally {
        busy = false;
        panel.classList.remove("busy");
      }
    }

    /** Begin, or go on where this browser stopped. `first` is the first thing that the visitor says. */
    async function start() {
      const before = training.view && !training.view.done ? training.view : await training.back();
      if (before && before.shown) {
        put(h("p", { class: "word hello" }, `Welcome back. ${NUMBERS[before.of - before.shown] || before.of - before.shown} of ${before.of} goals ${before.of - before.shown === 1 ? "is" : "are"} left.`));
        await turn({ say: "go on" });
      } else if (first) { await turn(() => training.begin("talk").then((view) => ({ say: view.say.slice(0, 1) }))); mine(first); await turn({ say: first }); } else await turn(() => training.begin("talk"));
    }

    const ready = start();
    return { panel, leave, ready, input };
  }

  /** Somebody at work has asked for the exam as well. */
  const owed = (due) => due ? h("p", {}, h("b", {}, "The exam is left: "), `six requests, due on ${day(due)}.`) : null;

  /** The teachers that fit now, each with a face. On the front page a click opens the talk right there. */
  function nexts(names, before) {
    if (!names.length) return [];
    const list = h("ul", { class: "nexts" }, names.map((id) => h("li", {}, h("a", { href: `/faculty/${id}#talk`, "data-next": id, onclick: (event) => { if (before && window.House.meet) { event.preventDefault(); before(); window.House.meet(id); } } }, h("span", {}, id)))));
    for (const link of $$("[data-next]", list)) window.House.card(link.dataset.next).then((card) => { const face = $("[data-face]", card); if (face) face.hidden = false; link.replaceChildren(...(face ? [face] : []), h("span", {}, card.dataset.name)); enliven(link); }).catch(() => link.closest("li").remove());
    return [h("p", {}, "These fit well now:"), list];
  }

  /** What an audience throws when it is happy. */
  function flowers(panel) {
    if (calm.matches) return;
    const rain = h("div", { class: "bravo", "aria-hidden": "true" }, Array.from({ length: 34 }, () => h("i")));
    for (const one of $$("i", rain)) {
      one.style.left = `${Math.random() * 100}%`;
      one.style.animationDelay = `${Math.random() * 900}ms`;
      one.style.animationDuration = `${1500 + Math.random() * 1500}ms`;
      one.style.setProperty("--turn", `${Math.round(Math.random() * 720 - 360)}deg`);
      one.style.setProperty("--drift", `${Math.round(Math.random() * 160 - 80)}px`);
      one.style.background = ["#19c37d", "#0b7a4b", "#edc256", "#9fe3c0", "#e97f66"][Math.floor(Math.random() * 5)];
    }
    panel.append(rain);
    setTimeout(() => rain.remove(), 4200);
  }

  // ---- the page of a teacher: talk in the first row, the path below

  const meet = $("[data-meet]");
  if (meet) {
    const teacher = meet.dataset.meet, name = meet.dataset.name, training = Training.of(teacher), say = $(".say", meet), figure = $(".figure[data-alive]", meet), room = h("div", { class: "talkroom" });
    let panel = null;
    const open = (first) => {
      if (panel) { panel.input.focus(); return; }
      const change = () => { meet.classList.add("talking"); say.hidden = true; say.after(room); panel = talk(room, { teacher, name, title: meet.dataset.title, figure, small: $("template[data-small]", meet)?.content.firstElementChild.cloneNode(true), level: 2, first, shut: () => { panel = null; meet.classList.remove("talking"); room.replaceWith(); say.hidden = false; $("[data-talk-to]", say).focus(); } }); };
      document.startViewTransition && !calm.matches ? document.startViewTransition(change) : change();
      meet.scrollIntoView({ block: "start" });
    };
    for (const link of $$(`[data-talk-to="${teacher}"]`)) link.addEventListener("click", (event) => { event.preventDefault(); open(); });
    if (location.hash === "#talk") {
      open();
      addEventListener("load", () => setTimeout(() => mouse.matches && panel?.input.focus({ preventScroll: true })));  // The browser goes to the address first and forgets the field.
    }
    addEventListener("hashchange", () => { if (location.hash === "#talk") open(); });

    // the path: each question and the scene report what was reached
    const rail = $("[data-rail]"), end = $("[data-end]");
    training.watch((view) => {
      for (const goal of view.goals) {
        $$(`[data-goal="${goal.id}"]`).forEach((stop) => stop.classList.toggle("done", goal.shown));
        if (goal.shown && goal.id !== "scene") settle($(`form[data-question="${goal.id.slice(1)}"]`), "");
      }
      const asked = view.goals.filter((goal) => goal.id !== "scene");
      for (const stop of ["case", "rule"]) $(`[data-stop=${stop}]`, rail).classList.toggle("done", view.shown > 0);  // Nobody answers right without them.
      $("[data-stop=questions]", rail).classList.toggle("done", asked.every((goal) => goal.shown));
      $("[data-stop=practice]", rail).classList.toggle("done", view.goals.some((goal) => goal.id === "scene" && goal.shown));
      $("[data-stop=done]", rail).classList.toggle("done", Boolean(view.done));
      const wait = $("[data-wait]", end);
      if (wait && view.done) { wait.removeAttribute("data-wait"); wait.textContent = `You reached all ${view.of} goals on ${day(view.done)}.`; end.append(h("p", { class: "acts" }, h("a", { class: "btn", href: "#exam" }, "Get it signed with an exam"))); }
      $("[data-count]", rail).textContent = view.done ? "All goals reached." : `${view.shown} of ${view.of} goals reached.`;
    });
    if (memory.read(`training:${teacher}`, null)) training.back(); else if (memory.read(`done:${teacher}`, null)) training.back(true);

    function settle(form, why) {
      if (!form || form.classList.contains("shown")) return;
      form.classList.add("shown");
      $("button[type=submit]", form).hidden = true;
      $("details", form).hidden = true;
      const fix = $(".fix", form);
      if (fix) fix.open = true;
      for (const input of $$("input", form)) input.checked = form.dataset.correct.split(" ").includes(input.value);
      $(".verdict", form).replaceChildren(h("b", { class: "good" }, "Right. "), why || "You have shown this.");
    }

    function finished(view) {
      const words = (view.say || []).find((item) => item.mood === "done");
      if (!words) return;
      const face = $("template[data-small]", meet)?.content.firstElementChild.cloneNode(true), done = view.say.find((item) => item.kind === "done");
      end.replaceChildren(h("div", { class: "bye" }, face || null, h("p", { class: "word done" }, words.text)), owed(done?.exam), h("p", { class: "acts" }, h("a", { class: "btn", href: "#exam" }, done?.exam ? "Go to the exam" : "Get it signed with an exam"), h("a", { class: "btn quiet", href: "/faculty" }, "See all teachers")), ...nexts(done?.next || []));
      if (face) { enliven(face); feel(face, "glad"); }
      flowers(end);
      feel(figure, "glad");
      end.closest("section").scrollIntoView({ block: "center" });
    }

    for (const form of $$("form[data-question]")) {
      const verdict = $(".verdict", form), button = $("button[type=submit]", form);
      button.hidden = false;
      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const chosen = $$("input:checked", form).map((input) => Number(input.value));
        if (!chosen.length) { verdict.textContent = "Choose an answer first."; return; }
        button.disabled = true;
        try {
          const out = await training.did({ question: Number(form.dataset.question), choose: chosen });
          if (out.right) { form.classList.remove("shown"); settle(form, `${out.line} ${out.why}`); finished(out); } else verdict.replaceChildren(h("b", { class: "bad" }, `${out.line} `), out.why || "Look at the case again and try once more.");
        } catch (problem) { verdict.textContent = problem.message; } finally { button.disabled = false; }
      });
    }
    window.House.rehearse = async () => { if (!training.view) await training.begin("path"); };  // The training has to be there before the practice begins.
    window.House.practised = async (play) => { finished(await training.did({ play }).catch(() => ({}))); };
  }

  Object.assign(window.House, { talk, Training, flowers, listed: list });
}
