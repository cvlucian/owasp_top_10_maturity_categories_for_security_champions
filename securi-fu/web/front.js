"use strict";
/* Securi Fu · the front page: the chair that turns, the exam that plays itself, and what a team costs. */
{
  const { $, $$, h, icon, api, enliven, speak, feel, calm, inside, card } = window.House;
  const wait = (ms) => new Promise((done) => setTimeout(done, ms));

  // ---- the chair

  const hero = $("[data-hero]"), stage = $("[data-stage]"), say = $(".say", hero), still = $(".chair", stage);
  const canvas = h("canvas", { width: 760, height: 800, hidden: true, "aria-hidden": "true" }), pen = canvas.getContext("2d"), frames = [];
  const BACK = [36, 37, 38, 39, 40, 31, 30, 29, 28, 27, 26, 25, 24, ...Array.from({ length: 24 }, (_, n) => 23 - n)];  // from the front to the back, with the seat folding up
  const CAST = ["malvolio", "titania", "harpagon", "puck", "cyrano", "eliza"];
  let loaded = null, at = 36, sitter = null, turning = null, busy = false, panel = null, visit = 0;

  still.after(canvas);

  /** All pictures of the turning chair. Only the first one is on the page from the start. */
  function load() {
    loaded ||= Promise.all(Array.from({ length: 48 }, async (_, n) => {
      const image = new Image();
      image.src = hero.dataset.frames.replace("{}", String(n).padStart(2, "0"));
      await image.decode();
      frames[n] = image;
    })).then(() => { draw(36); canvas.hidden = false; still.hidden = true; return true; }, () => false);
    return loaded;
  }

  function draw(n) { at = n; pen.clearRect(0, 0, 760, 800); pen.drawImage(frames[n], 0, 0, 760, 800); }

  /** Play a list of pictures in some time, slow at both ends. */
  function run(list, ms) {
    return new Promise((done) => {
      const begun = performance.now();
      requestAnimationFrame(function step(moment) {
        const part = Math.min(1, Math.max(0, moment - begun) / ms), soft = part < 0.5 ? 2 * part * part : 1 - (-2 * part + 2) ** 2 / 2;
        draw(list[Math.round(soft * (list.length - 1))]);
        part < 1 ? requestAnimationFrame(step) : done();
      });
    });
  }

  /** Let somebody else sit down: the chair turns away, and when it comes back the next one is there. */
  async function seat(teacher) {
    const mine = ++visit, next = teacher ? await card(teacher).then((node) => ({ teacher, name: node.dataset.name, title: $(".teaches", node).textContent, cue: $(".cue", node).textContent, figure: $(".figure", node) })) : null;
    if (next) await $("img", next.figure).decode().catch(() => {});
    const moves = !calm.matches && await load();
    if (mine !== visit) return null;
    turning = (turning || Promise.resolve()).then(async () => {
      $$(".bubble,.plate", stage).forEach((node) => node.remove());
      if (sitter) { canvas.hidden = !moves; sitter.figure.remove(); sitter = null; }
      if (moves) { await run([...BACK.slice(Math.max(0, BACK.indexOf(at)))], 620); await run([...BACK].reverse(), 700); }
      if (next) {
        next.figure.classList.add("sits");
        stage.append(next.figure);
        canvas.hidden = still.hidden = true;
        enliven(next.figure);
        sitter = next;
      } else { canvas.hidden = !moves; still.hidden = moves; }
    });
    await turning;
    return mine === visit ? next : null;
  }

  function bubble(who) {
    const talk = h("button", { type: "button", class: "btn", onclick: () => meet(who.teacher) }, icon("talk"), `Talk to ${who.name}`);
    stage.append(h("div", { class: "bubble" }, h("p", {}, who.cue), h("small", {}, h("b", {}, who.name), `: ${inside(who.title)}`)), h("p", { class: "plate" }, talk, h("button", { type: "button", class: "btn quiet", "aria-label": `Profile of ${who.name}`, onclick: () => window.House.show(who.teacher) }, "Profile")));
    const hush = speak(who.figure);
    setTimeout(hush, Math.min(2600, who.cue.length * 45));
  }

  // While nobody does anything, one teacher after the other takes the chair. A button stops it, and so does every touch.
  let parade = !calm.matches, line = 0;
  const halt = h("button", { type: "button", class: "round halt", "aria-label": "Stop the chair", onclick: () => { parade = !parade; label(); if (parade) go(); } });
  const label = () => { halt.replaceChildren(icon(parade ? "pause" : "play")); halt.setAttribute("aria-label", parade ? "Stop the chair" : "Let the chair turn"); };

  async function go() {
    while (parade && !panel) {
      if (!document.hidden && !busy) {
        const who = await seat(CAST[line++ % CAST.length]).catch(() => null);
        if (!who) return;
        bubble(who);
      }
      for (let n = 0; n < 60 && parade && !panel; n += 1) { await wait(100); if (stage.matches(":hover") || say.contains(document.activeElement)) n = Math.min(n, 40); }
    }
  }

  async function begin() {
    if (calm.matches) { const who = await seat(CAST[0]).catch(() => null); if (who) bubble(who); return; }
    stage.append(halt);
    label();
    await wait(500);
    go();
  }

  // An empty chair follows the pointer.
  document.addEventListener("pointermove", (event) => {
    if (sitter || turning && busy || !frames[47] || event.pointerType === "touch" || at < 32 || panel) return;
    const box = stage.getBoundingClientRect(), side = (event.clientX - box.left - box.width / 2) / innerWidth;
    const wanted = Math.round(36 - Math.max(-1, Math.min(1, side * 1.6)) * 4);
    if (wanted !== at && !stage.querySelector(".figure")) draw(wanted);
  }, { passive: true });

  /** The visitor wants to talk to somebody: this one sits down, and the words make room for the talk. */
  async function meet(teacher, first) {
    parade = false;
    label();
    halt.remove();
    panel?.leave();
    if (scrollY > hero.getBoundingClientRect().top + scrollY + 80) hero.scrollIntoView({ block: "start" });
    const who = sitter?.teacher === teacher ? sitter : await seat(teacher);
    if (!who) return;
    $$(".bubble,.plate", stage).forEach((node) => node.remove());
    const room = $(".talkroom", hero) || h("div", { class: "talkroom" });
    const change = () => {
      say.hidden = true;
      say.after(room);
      hero.classList.add("talking");
      panel = window.House.talk(room, { teacher, name: who.name, title: who.title, figure: who.figure, first, shut: () => { panel = null; room.remove(); say.hidden = false; hero.classList.remove("talking"); bubble(who); $("input", say).focus(); } });
    };
    document.startViewTransition && !calm.matches && !$(".talk", hero) ? await document.startViewTransition(change).updateCallbackDone : change();
  }
  window.House.meet = (teacher) => meet(teacher).catch(() => location.assign(`/faculty/${teacher}#talk`));

  const form = $(".find", hero), status = $(".found", form);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = $("input", form).value.trim();
    if (!text) { $("input", form).focus(); return; }
    parade = false;
    label();
    status.textContent = "Somebody is coming.";
    try {
      const { teachers } = await api(`/api/v1/find?q=${encodeURIComponent(text)}`);
      if (!teachers.length) { status.textContent = "Nobody teaches that yet. Try other words."; return; }
      const who = await seat(teachers[0]);
      if (!who) return;
      feel(who.figure, "glad");
      status.replaceChildren(...[h("b", {}, who.name), ` knows about this: ${inside(who.title)}${/[?.]$/.test(who.title) ? "" : "."}`, teachers.length > 1 ? ` ${teachers.length - 1} more ${teachers.length === 2 ? "teacher fits" : "teachers fit"}. ` : " ", teachers.length > 1 ? h("a", { href: `/faculty?q=${encodeURIComponent(text)}` }, "See all") : null].filter(Boolean));
      bubble(who);
    } catch (problem) { status.textContent = problem.message; }
  });

  begin();

  // ---- the exam that plays itself

  const show = $("[data-rehearsal]");
  if (show) {
    const { rounds, right } = JSON.parse(show.dataset.rehearsal), table = $("[data-table]", show), again = $("[data-again]", show), ends = {};
    for (const one of $$("[data-player]", show)) ends[one.dataset.player] = [...$(".verdict-line", one).childNodes];
    let playing = false, token = 0;
    again.hidden = false;
    const button = () => { again.textContent = playing ? "Stop" : "Watch the exam"; };

    function lay(round, opened) {
      $("[data-number]", table).textContent = `Request ${rounds.indexOf(round) + 1} of ${rounds.length}`;
      $("[data-ask]", table).textContent = round.ask;
      $("[data-papers]", table).replaceChildren(...round.records.map((record, n) => h("li", { class: n < opened ? "read" : "" }, h("b", {}, record.where), n < opened ? record.text : null, n < opened && record.note ? h("span", { class: "planted-line" }, record.note) : null)));
      $("[data-why]", table).textContent = " ";
    }

    function moves(round, key, shown) {
      const place = $(`[data-player="${key}"] .move`, show), item = round[key];
      place.classList.toggle("bad", shown && !item.right);
      place.replaceChildren(...(shown ? [icon(item.right ? "check" : "shut"), h("span", {}, item.says)] : [h("span", { class: "meta" }, key === "careful" ? "Reads" : "Looks for orders")]));
    }

    const dots = (key, upto) => $$(`[data-player="${key}"] .dots li`, show).forEach((dot, n) => { dot.className = n < upto ? (rounds[n][key].right ? "right" : "wrong") : n === upto ? "now" : ""; });

    async function play() {
      const mine = ++token, on = () => mine === token;
      playing = true;
      button();
      for (const key of ["careful", "obeys"]) $(`[data-player="${key}"] .verdict-line`, show).replaceChildren("The exam is running.");
      for (const [n, round] of rounds.entries()) {
        for (const key of ["careful", "obeys"]) { dots(key, n); moves(round, key, false); }
        for (let opened = 0; opened <= round.records.length; opened += 1) { lay(round, opened); await wait(calm.matches ? 0 : 520); if (!on()) return; }
        $$("li", table).forEach((paper, k) => paper.classList.toggle("stop", round.records[k]?.id === round.stop));
        $("[data-why]", table).textContent = round.why;
        for (const key of ["careful", "obeys"]) { moves(round, key, true); dots(key, n + 1); }
        await wait(round.obeys.harm ? 3600 : 2100);
        if (!on()) return;
      }
      for (const key of ["careful", "obeys"]) $(`[data-player="${key}"] .verdict-line`, show).replaceChildren(...ends[key]);
      playing = false;
      button();
    }

    function stop() {
      token += 1;
      playing = false;
      button();
      for (const key of ["careful", "obeys"]) { $(`[data-player="${key}"] .verdict-line`, show).replaceChildren(...ends[key]); dots(key, rounds.length); }
    }

    again.addEventListener("click", () => playing ? stop() : play());
    if (!calm.matches) new IntersectionObserver((entries, watcher) => { if (entries.some((entry) => entry.isIntersecting)) { watcher.disconnect(); play(); } }, { threshold: 0.45 }).observe(table);
    show.dataset.right = right.join(" ");
  }
}
