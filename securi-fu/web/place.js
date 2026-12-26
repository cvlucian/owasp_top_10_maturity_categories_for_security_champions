"use strict";
/* Securi Fu · your place next to AI: guess, sort, choose. Everything stays in this browser. */
{
  const { $, $$, h, memory, calm, enliven } = window.House;

  // ---- a hundred seats: the guess and the forecast

  for (const box of $$("[data-guess]")) {
    const truth = JSON.parse(box.dataset.guess), seats = $$(".hundred > svg path", box), picture = $(".hundred > svg", box), knobs = $$("[data-knob]", box), answer = $("[data-truth]", box), reveal = $("[data-reveal]", box);
    const guess = { ...truth.guess };
    let shown = false;

    function paint(shares, slow) {
      const kinds = seats.map((_, n) => n < shares.alone ? "alone" : n < 100 - shares.machine ? "both" : "machine");
      seats.forEach((seat, n) => { const wear = () => seat.setAttribute("class", kinds[n]); slow && !calm.matches ? setTimeout(wear, n * 9) : wear(); });
      for (const count of $$("[data-count]", box)) count.textContent = count.dataset.count === "both" ? 100 - shares.alone - shares.machine : shares[count.dataset.count];
      picture.setAttribute("aria-label", `100 pieces of work: ${shares.alone} by people without AI, ${100 - shares.alone - shares.machine} by people with AI, ${shares.machine} by AI alone`);
    }

    for (const knob of knobs) {
      knob.parentElement.hidden = false;
      knob.addEventListener("input", () => {
        const other = knob.dataset.knob === "alone" ? "machine" : "alone";
        guess[knob.dataset.knob] = Number(knob.value);
        if (guess.alone + guess.machine > 100) { guess[other] = 100 - guess[knob.dataset.knob]; knobs.find((item) => item.dataset.knob === other).value = guess[other]; }
        if (shown) { shown = false; answer.hidden = true; reveal.textContent = "Show me the forecast"; }
        paint(guess);
      });
    }
    answer.hidden = true;
    reveal.parentElement.hidden = false;
    reveal.addEventListener("click", () => {
      shown = !shown;
      answer.hidden = !shown;
      reveal.textContent = shown ? "Back to my guess" : "Show me the forecast";
      paint(shown ? truth : guess, true);
      const off = (Math.abs(guess.alone - truth.alone) + Math.abs(guess.machine - truth.machine) + Math.abs(guess.alone + guess.machine - truth.alone - truth.machine)) / 2;
      $("[data-off]", box).textContent = off === 0 ? "You guessed exactly what they expect." : off <= 12 ? `Very close. Only ${off} seats sit somewhere else.` : `${off} seats sit somewhere else than you thought.`;
    });
    paint(guess);
  }

  // ---- the tide

  const tank = $("[data-tide]");
  if (tank) {
    const { from, start, half } = JSON.parse(tank.dataset.tide), slide = $("[data-years]", tank), water = $(".water", tank), float = $(".float", tank);
    const at = (year) => 100 - (100 - start) * 2 ** (-(year - from) / half);
    const rise = (year) => { const level = Math.round(at(year)); water.style.height = float.style.bottom = `${level * 0.74}%`; $("[data-level]", tank).textContent = level; $("[data-year]", tank).textContent = Math.floor(year); };
    slide.parentElement.hidden = false;
    slide.addEventListener("input", () => { held = true; rise(Number(slide.value)); });
    let held = false;
    if (!calm.matches) {
      rise(from);
      slide.value = from;
      new IntersectionObserver((entries, watcher) => {
        if (!entries.some((entry) => entry.isIntersecting)) return;
        watcher.disconnect();
        const begun = performance.now();
        requestAnimationFrame(function step(moment) {
          if (held) return;
          const part = Math.min(1, (moment - begun) / 4200), year = from + (2030 - from) * part;
          slide.value = year;
          rise(year);
          if (part < 1) requestAnimationFrame(step);
        });
      }, { threshold: 0.5 }).observe(tank);
    } else rise(2030);
  }

  // ---- the week

  const tasks = $$(".week li"), tally = $("[data-tally]");
  if (tasks.length) {
    const words = { alone: "you do", both: "you and AI do together", machine: "AI does alone" };
    for (const task of tasks) {
      const answer = $("[data-answer]", task), chips = $$("[data-pick]", task);
      answer.hidden = true;
      $(".choose", task).hidden = false;
      for (const chip of chips) {
        chip.addEventListener("click", () => {
          for (const other of chips) other.setAttribute("aria-pressed", String(other === chip));
          task.dataset.mine = chip.dataset.pick;
          task.classList.toggle("same", chip.dataset.pick === task.dataset.best);
          answer.hidden = false;
          const done = tasks.filter((item) => item.dataset.mine);
          tally.hidden = done.length < tasks.length;
          if (!tally.hidden) {
            const counts = Object.keys(words).map((key) => [key, done.filter((item) => item.dataset.mine === key).length]).filter(([, count]) => count), same = done.filter((item) => item.dataset.mine === item.dataset.best).length;
            tally.replaceChildren(h("p", { class: "lead" }, h("b", {}, "Your week: "), counts.map(([key, count], n) => [n ? (n === counts.length - 1 ? " and " : ", ") : "", h("b", { class: key }, String(count)), ` ${words[key]}`]), "."), h("p", {}, `In ${same} of ${tasks.length} tasks you and the studies agree.`));
          }
        });
      }
    }
  }

  // ---- five moments and a part

  const form = $("[data-moments]");
  if (form) {
    const roles = $("[data-roles]"), title = $("[data-parts-title]"), all = title.textContent, keep = $("[data-keep]"), part = $("#part");
    $(".acts", form).hidden = false;

    function show(key, jump) {
      for (const role of $$("[data-role]", roles)) role.hidden = Boolean(key) && role.dataset.role !== key;
      roles.classList.toggle("one", Boolean(key));
      title.textContent = key ? "This is your place" : all;
      keep.hidden = !key;
      if (key && jump) { part.scrollIntoView({ block: "start" }); part.focus({ preventScroll: true }); }
      enliven(roles);
    }

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const chosen = [...new FormData(form).values()], missing = $$("fieldset", form).length - chosen.length;
      if (missing) { $(".status", form).textContent = missing === 1 ? "One moment is still open." : `${missing} moments are still open.`; return; }
      $(".status", form).textContent = "";
      const count = (key) => chosen.filter((item) => item === key).length, best = [...chosen].sort((a, b) => count(b) - count(a) || chosen.indexOf(a) - chosen.indexOf(b))[0];
      memory.write("place", best);
      show(best, true);
    });
    $("[data-again]", keep).addEventListener("click", () => { memory.write("place", null); form.reset(); show(null); $("#moments").scrollIntoView({ block: "start" }); });
    if (memory.read("place", null)) show(memory.read("place", null), false);
  }
}
