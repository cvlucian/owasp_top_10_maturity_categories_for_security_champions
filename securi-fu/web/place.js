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
    let mine = null;
    $(".acts", form).hidden = false;

    /** With a part the lights go down, and it sits down in the empty chair. */
    function show(key, jump) {
      for (const role of $$("[data-role]", roles)) { role.hidden = Boolean(key) && role.dataset.role !== key; if (role.dataset.role === key) mine = role; }
      roles.classList.toggle("one", Boolean(key));
      part.classList.toggle("velvet", Boolean(key));
      title.textContent = key ? `You are ${mine.dataset.part.replace(/^T/, "t")}` : all;
      keep.hidden = !key;
      $(".spot > img", roles)?.remove();
      if (key) $(".spot", mine).prepend(h("img", { src: roles.dataset.empty, alt: "", width: 720, height: 960 }));
      if (key && jump) {
        part.scrollIntoView({ block: "start" });
        part.focus({ preventScroll: true });
        if (!calm.matches) { part.classList.add("before"); setTimeout(() => part.classList.remove("before"), 1100); }
      }
      enliven(roles);
    }

    /** The visitor's part as a picture of 1080 by 1350 points. It is drawn here, and nobody else gets it. */
    async function picture() {
      const [wide, high] = [1080, 1350], board = h("canvas", { width: wide, height: high }), pen = board.getContext("2d"), figure = $(".spot .figure", mine), mark = new Image();
      mark.src = roles.dataset.mark;
      await Promise.all([$("img", figure).decode(), mark.decode(), document.fonts.load("760 96px Bricolage"), document.fonts.load("400 40px DM")]);
      pen.fillStyle = "#053a25";
      pen.fillRect(0, 0, wide, high);
      const light = pen.createRadialGradient(540, 880, 60, 540, 880, 620);
      light.addColorStop(0, "#3fae7c"); light.addColorStop(0.55, "#12613f"); light.addColorStop(1, "#053a2500");
      pen.fillStyle = light;
      pen.fillRect(0, 0, wide, high);
      const size = 690, left = (wide - size) / 2, top = 328, unit = size / 100;
      pen.drawImage($("img", figure), left, top, size, size / 0.75);
      pen.save(); pen.translate(left, top); pen.scale(unit, unit);  // Pupils and mouth lie on top of the picture on the page, so they are drawn here as well.
      for (const dot of $$(".pupil circle", figure)) { pen.fillStyle = dot.matches(".glint") ? "#fff" : "#14201b"; pen.beginPath(); pen.arc(dot.cx.baseVal.value, dot.cy.baseVal.value, dot.r.baseVal.value, 0, 7); pen.fill(); }
      const mouth = $(".mouth", figure), [x, y, half] = mouth.dataset.at.split(" ").map(Number);
      pen.strokeStyle = getComputedStyle(mouth).stroke; pen.lineWidth = 0.9; pen.lineCap = "round";
      pen.stroke(new Path2D(`M${x - half} ${y}Q${x} ${y + half * 0.95} ${x + half} ${y}`));
      pen.restore();
      pen.textAlign = "center";
      pen.fillStyle = "#abd2be"; pen.font = "400 38px DM"; pen.fillText("My place next to AI", 540, 108);
      pen.fillStyle = "#fff"; pen.font = "760 112px Bricolage"; pen.letterSpacing = "-3px"; pen.fillText(mine.dataset.part, 540, 222);
      pen.letterSpacing = "0px"; pen.fillStyle = "#d9eee3"; pen.font = "400 38px DM";
      const lines = [""];
      for (const word of mine.dataset.line.split(" ")) { const next = `${lines.at(-1)} ${word}`.trim(); if (pen.measureText(next).width > 860) lines.push(word); else lines[lines.length - 1] = next; }
      lines.forEach((line, n) => pen.fillText(line, 540, 296 + 50 * n));
      const text = `Find yours: ${location.host}/your-place`;
      pen.font = "700 34px DM"; pen.fillStyle = "#fff";
      const long = pen.measureText(text).width;
      pen.drawImage(mark, 540 - long / 2 - 74, 1262, 56, 56);
      pen.fillText(text, 540, 1302);
      return new Promise((done) => board.toBlob(done, "image/png"));
    }

    $("[data-picture]", keep).addEventListener("click", async (event) => {
      const button = event.currentTarget, name = `my-place-${mine.dataset.part.split(" ").pop().toLowerCase()}.png`;
      button.disabled = true;
      try {
        const file = new File([await picture()], name, { type: "image/png" });
        if (matchMedia("(pointer: coarse)").matches && navigator.canShare?.({ files: [file] })) await navigator.share({ files: [file] });
        else { const link = h("a", { href: URL.createObjectURL(file), download: name }); link.click(); setTimeout(() => URL.revokeObjectURL(link.href), 4000); }
      } catch (problem) { if (problem.name !== "AbortError") button.textContent = "This browser cannot draw it"; } finally { button.disabled = false; }
    });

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
