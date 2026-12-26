"use strict";
/* Securi Fu · checks a certificate or an evidence pack in the browser: signature, issuer, dates, the list of withdrawn ones, and every certificate that a pack names. */
{
  const { $, h, icon, day, api } = window.House;
  const bytes = (text) => new TextEncoder().encode(text);
  const hash = async (raw) => new Uint8Array(await crypto.subtle.digest("SHA-256", raw));
  const same = (a, b) => canon(a) === canon(b);

  /** One exact way to write JSON (RFC 8785), so that both sides hash the same bytes. */
  function canon(value) {
    if (Array.isArray(value)) return `[${value.map(canon).join(",")}]`;
    if (value && typeof value === "object") return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${canon(value[key])}`).join(",")}}`;
    return JSON.stringify(value);
  }

  function base58(text) {
    const letters = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
    const out = [];
    for (const letter of text) {
      let carry = letters.indexOf(letter);
      if (carry < 0) throw new Error("Not base58");
      for (let i = 0; i < out.length; i++) { carry += out[i] * 58; out[i] = carry & 255; carry >>= 8; }
      while (carry) { out.push(carry & 255); carry >>= 8; }
    }
    for (const letter of text) { if (letter !== "1") break; out.push(0); }
    return new Uint8Array(out.reverse());
  }

  const base64 = (text) => Uint8Array.from(atob(text.replace(/-/g, "+").replace(/_/g, "/")), (letter) => letter.charCodeAt(0));
  const digest = async (value) => `sha256:${[...await hash(bytes(canon(value)))].map((byte) => byte.toString(16).padStart(2, "0")).join("")}`;
  const read = async (address) => (await fetch(address, { cache: "no-cache" })).json();

  /** One of our public keys for certificates, by its name. Null when it is not ours or does not count any more. */
  async function keyOf(issuer, name) {
    const method = issuer.assertionMethod.includes(name) && issuer.verificationMethod.find((item) => item.id === name), raw = method && base58(method.publicKeyMultibase.slice(1));
    return raw && raw[0] === 0xed && raw[1] === 0x01 ? crypto.subtle.importKey("raw", raw.slice(2), { name: "Ed25519" }, false, ["verify"]) : null;
  }

  /** The Data Integrity proof with the suite eddsa-jcs-2022. */
  async function signed(record, issuer) {
    const { proof, ...body } = record;
    if (proof?.type !== "DataIntegrityProof" || proof.cryptosuite !== "eddsa-jcs-2022" || proof.proofPurpose !== "assertionMethod") return false;
    const { proofValue, ...rest } = proof, key = await keyOf(issuer, proof.verificationMethod), message = new Uint8Array(64);
    if (!key || !same(proof["@context"], body["@context"])) return false;
    message.set(await hash(bytes(canon(rest))), 0);
    message.set(await hash(bytes(canon(body))), 32);
    return crypto.subtle.verify({ name: "Ed25519" }, key, base58(proofValue.slice(1)), message);
  }

  async function withdrawn(record, issuer) {
    const status = record.credentialStatus, index = Number(status.statusListIndex);
    const list = await read(new URL(status.statusListCredential).pathname);
    if (list.issuer !== issuer.id || list.id !== status.statusListCredential || !(await signed(list, issuer))) throw new Error("The list is not ours");
    const packed = base64(list.credentialSubject.encodedList.slice(1));
    const bits = new Uint8Array(await new Response(new Blob([packed]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
    return Boolean(bits[index >> 3] & (128 >> (index & 7)));
  }

  /** Returns a list of [good, sentence]. */
  async function check(record) {
    const issuer = await read("/.well-known/did.json"), out = [];
    const from = typeof record.issuer === "object" ? record.issuer?.id : record.issuer;
    if (from !== issuer.id) return [[false, `This record names another issuer: ${String(from).slice(0, 120)}.`]];
    out.push([true, `Issued by ${issuer.id}.`]);
    if (!(await signed(record, issuer))) return [...out, [false, "The signature does not match the content. Something was changed."]];
    out.push([true, "The signature matches. Nothing was changed."]);
    const now = new Date().toISOString();
    out.push(record.validUntil > now ? [true, `It counts until ${day(record.validUntil)}.`] : [false, `It counted until ${day(record.validUntil)}.`]);
    const gone = await withdrawn(record, issuer);
    out.push([!gone, gone ? "The academy has withdrawn it." : "It has not been withdrawn."]);
    if (record.credentialSubject.agentBuild) {  // The record itself cannot know what became of the agent. The academy does.
      const number = String(record.id).match(/[0-9a-f]{24}/)?.[0], standing = number && (await fetch(`/c/${number}.json`, { cache: "no-cache" })).headers.get("securifu-standing");
      out.push(standing === "stale" ? [false, "The agent has changed since the exam. Its model, instructions, tools or permissions are different now."] : standing === "chair left" ? [false, "This agent was retired."] : [true, `It counts only for the build ${record.credentialSubject.agentBuild}.`]);
    }
    return out;
  }

  // ---- evidence packs

  /** The lines of the ledger: each one fits its own digest, and neighbours name each other. */
  async function chained(lines) {
    for (const [place, { hash: claimed, ...line }] of lines.entries()) {
      if (await digest(line) !== claimed) return false;
      const before = lines[place - 1];
      if (before && before.seq === line.seq - 1 && before.hash !== line.prev) return false;
    }
    return true;
  }

  /** Every certificate that a pack names, looked up on its public page. Eight at a time. */
  async function looked(certificates, issuer, tell) {
    const found = { good: 0, over: 0, gone: 0, changed: 0, wrong: [] }, lists = new Map(), waiting = [...certificates];
    const one = async (item) => {
      const number = String(item.id).match(/^[0-9a-f]{24}$/)?.[0], answer = number && await fetch(`/c/${number}.json`, { cache: "no-cache" });
      if (!answer?.ok) { answer?.status === 410 ? found.gone++ : found.wrong.push(number || "a number that is none"); return; }
      const record = await answer.json(), until = record.validUntil;
      if (!(await signed(record, issuer)) || until !== item.until) { found.wrong.push(number); return; }
      const list = record.credentialStatus.statusListCredential;
      if (!lists.has(list)) lists.set(list, withdrawn(record, issuer).then(() => true));
      await lists.get(list);
      const standing = answer.headers.get("securifu-standing") || "valid";
      if (await withdrawn(record, issuer) || standing.startsWith("withdrawn")) found.gone++; else if (until <= new Date().toISOString()) found.over++; else if (standing !== "valid") found.changed++; else found.good++;
    };
    const work = async () => { while (waiting.length) { await one(waiting.shift()); tell(certificates.length - waiting.length); } };
    await Promise.all(Array.from({ length: 8 }, work));
    return found;
  }

  const plural = (count, one, more) => `${count.toLocaleString("en-GB")} ${count === 1 ? one : more}`;

  /** Returns a list of [good, sentence] like check(). */
  async function checkPack(file, tell) {
    const issuer = await read("/.well-known/did.json"), { pack, signature } = file, key = await keyOf(issuer, signature?.key), raw = bytes(canon(pack));
    if (!key) return [[false, `This pack was not signed by ${issuer.id}.`]];
    if (!(await crypto.subtle.verify({ name: "Ed25519" }, key, base64(String(signature.value)), raw)) || await digest(pack) !== file.digest) return [[false, "The signature does not match the content. Something was changed."]];
    const out = [[true, `Signed by ${issuer.id}. Nothing was changed.`]];
    if (pack.sample) out.push([true, "This is a sample. The people in it are invented, and it proves nothing about anybody."]);
    out.push([true, `It describes ${pack.organisation.name} from ${day(pack.from)} to ${day(pack.to)}, as it was on ${day(pack.made)}.`]);
    const whole = pack.ledger.whole && await chained(pack.ledger.lines);
    out.push([whole, whole ? `The list of changes is whole: ${plural(pack.ledger.lines.length, "line", "lines")}, each fits its digest.` : "The list of changes has a gap or a line that was changed."]);
    if (pack.credentials.length) {
      const found = await looked(pack.credentials, issuer, tell);
      out.push([!found.wrong.length, `${plural(pack.credentials.length, "certificate was", "certificates were")} looked up on public pages: ${[[found.good, "count today"], [found.changed, "belong to agents that have changed or left since"], [found.over, "have run out"], [found.gone, "were withdrawn or removed since"], [found.wrong.length, "do not fit"]].filter(([count]) => count).map(([count, text]) => `${count} ${text}`).join(", ")}.`]);
      if (found.wrong.length) out.push([false, `These do not fit: ${found.wrong.slice(0, 8).join(", ")}.`]);
    }
    return out;
  }

  /** What an auditor reads first, and what a printer needs. */
  function report({ pack, digest: name }) {
    const rows = pack.learners.filter((learner) => !learner.left).map((learner) => {
      const mine = (list) => list.filter((item) => item.chair === learner.chair), given = mine(pack.assignments), held = mine(pack.credentials).filter((item) => item.state === "valid");
      return [[learner.name || learner.email, h("small", {}, learner.kind === "agent" ? `AI agent of ${learner.keeper || "nobody"}` : learner.email || "")], given.length ? `${given.filter((item) => item.done).length} of ${given.length}` : "None given",
        ...[given.filter((item) => item.late), mine(pack.trainings), mine(pack.exams).filter((item) => item.passed), held].map((list) => list.length ? String(list.length) : null)];
    });
    /** On a phone each row is a card, so every cell carries the name of its column. */
    const table = (label, heads, lines) => h("div", { class: "scroll", tabIndex: 0, role: "region", "aria-label": label }, h("table", { class: "list" }, h("thead", {}, h("tr", {}, heads.map((text) => h("th", { scope: "col" }, text)))),
      h("tbody", {}, lines.map(([first, ...rest]) => h("tr", {}, h("th", { scope: "row" }, first), rest.map((cell, n) => h("td", { "data-head": heads[n + 1] }, cell)))))));
    return h("div", { class: "report" }, h("h2", {}, `Training record of ${pack.organisation.name}`), h("p", { class: "lead" }, `${day(pack.from)} to ${day(pack.to)}${pack.sample ? ". A sample with invented people" : ""}`),
      h("h3", {}, "People and agents"), table("People and agents", ["Name", "Lessons done", "Late", "Trainings", "Exams passed", "Certificates that count"], rows),
      pack.map.length ? h("h3", {}, "Rules that the lessons support") : null, pack.map.length ? table("Rules", ["Rule", "People with every lesson"], pack.map.map((rule) => [`${rule.name}, ${rule.clause}`, `${rule.complete} of ${rule.people}`])) : null,
      h("p", { class: "meta" }, `${pack.map_note} ${pack.about}`), h("p", { class: "meta" }, `Digest of the pack: ${name}`),
      h("p", { class: "acts" }, h("button", { type: "button", class: "btn", onclick: () => print() }, "Print this record")));
  }

  // ---- the page

  async function show(place, work) {
    place.replaceChildren(h("p", {}, "Checking"));
    const reach = () => { if (place.getBoundingClientRect().bottom > innerHeight || place.getBoundingClientRect().top < 0) place.scrollIntoView({ block: place.offsetHeight > innerHeight / 2 ? "start" : "center" }); };  // The answer must not wait below the edge of the screen.
    reach();
    let lines, file;
    try {
      file = await work();
      lines = file?.pack ? await checkPack(file, (count) => place.replaceChildren(h("p", {}, `Checking certificate ${count} of ${file.pack.credentials.length}`))) : await check(file);
    } catch (problem) {
      const old = problem.name === "NotSupportedError" || typeof DecompressionStream === "undefined";
      lines = [[false, old ? "This browser cannot check the signature. Use a newer one, or the tool on the page about the exam." : problem instanceof SyntaxError ? "This is not a complete record. Paste the whole file." : "The check could not be finished. Try again in a moment."]];
    }
    const good = lines.every(([ok]) => ok);
    place.replaceChildren(h("p", { class: `state ${good ? "good" : "bad"}` }, icon(good ? "check" : "stop"), good ? "Everything matches" : "This does not hold"),
      h("ul", { class: "checks" }, lines.map(([ok, text]) => h("li", { class: ok ? "good" : "bad" }, icon(ok ? "check" : "stop"), h("span", {}, text)))));
    $("[data-report]")?.replaceChildren(...(file?.pack && good ? [report(file)] : []));
    reach();
    place.tabIndex = -1;
    place.focus({ preventScroll: true });
  }

  const card = $("[data-credential]");
  if (card) {
    const button = $("[data-check]", card);
    button.hidden = false;
    button.addEventListener("click", () => { button.hidden = true; show($("[role=status]", card), async () => (await fetch(card.dataset.credential, { cache: "no-cache" })).json()); });
  }
  $("[data-print]")?.addEventListener("click", () => print());
  $("[data-name]")?.addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    try { await api(`/api/v1/credentials/${button.dataset.name}/name`, { on: Boolean(button.dataset.on) }); location.reload(); } catch (problem) { button.disabled = false; $(".yours [role=status]").textContent = problem.message; }
  });

  const desk = $("[data-verify]");
  if (desk) {
    const place = $("[data-result]"), parsed = (text) => { const file = JSON.parse(text); if (!file || !(file.pack && file.signature || file.proof && file.credentialSubject)) throw new SyntaxError("incomplete"); return file; };
    const take = (file) => file && show(place, async () => parsed(await file.text())), choose = $("input[type=file]", desk), drop = $(".drop", desk);
    choose.addEventListener("change", () => take(choose.files[0]));
    for (const name of ["dragover", "dragleave", "drop"]) drop.addEventListener(name, (event) => { event.preventDefault(); drop.classList.toggle("over", name === "dragover"); if (name === "drop") take(event.dataTransfer.files[0]); });
    desk.addEventListener("submit", (event) => { event.preventDefault(); if (desk.elements.record.value.trim()) show(place, async () => parsed(desk.elements.record.value)); });
    const sample = $("[data-sample]", desk);
    sample.addEventListener("click", () => show(place, () => read("/sample-evidence.json")));
    if (location.hash === "#sample") sample.click();
  }
  $("[data-goto]")?.addEventListener("submit", (event) => {
    event.preventDefault();
    const number = event.target.number.value.trim().match(/([0-9a-f]{24})(?:\.json)?\/?$/)?.[1];
    if (number) location.assign(`/c/${number}`); else $("[role=status]", event.target).textContent = "That is no certificate number. It has 24 letters and digits.";
  });
}
