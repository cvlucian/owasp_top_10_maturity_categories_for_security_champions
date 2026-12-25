"use strict";
/* Securi Fu · checks a certificate in the browser: signature, issuer, dates and the list of withdrawn ones. */
{
  const { $, h, icon, day } = window.House;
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

  /** The Data Integrity proof with the suite eddsa-jcs-2022. */
  async function signed(record, issuer) {
    const { proof, ...body } = record;
    if (proof?.type !== "DataIntegrityProof" || proof.cryptosuite !== "eddsa-jcs-2022" || proof.proofPurpose !== "assertionMethod") return false;
    if (!issuer.assertionMethod.includes(proof.verificationMethod) || !same(proof["@context"], body["@context"])) return false;
    const method = issuer.verificationMethod.find((item) => item.id === proof.verificationMethod);
    const { proofValue, ...rest } = proof, raw = base58(method.publicKeyMultibase.slice(1));
    if (raw[0] !== 0xed || raw[1] !== 0x01) return false;
    const key = await crypto.subtle.importKey("raw", raw.slice(2), { name: "Ed25519" }, false, ["verify"]);
    const message = new Uint8Array(64);
    message.set(await hash(bytes(canon(rest))), 0);
    message.set(await hash(bytes(canon(body))), 32);
    return crypto.subtle.verify({ name: "Ed25519" }, key, base58(proofValue.slice(1)), message);
  }

  async function withdrawn(record, issuer) {
    const status = record.credentialStatus, index = Number(status.statusListIndex);
    const list = await (await fetch(new URL(status.statusListCredential).pathname, { cache: "no-cache" })).json();
    if (list.issuer !== issuer.id || list.id !== status.statusListCredential || !(await signed(list, issuer))) throw new Error("The list is not ours");
    const packed = Uint8Array.from(atob(list.credentialSubject.encodedList.slice(1).replace(/-/g, "+").replace(/_/g, "/")), (letter) => letter.charCodeAt(0));
    const bits = new Uint8Array(await new Response(new Blob([packed]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
    return Boolean(bits[index >> 3] & (128 >> (index & 7)));
  }

  /** Returns a list of [good, sentence]. */
  async function check(record) {
    const issuer = await (await fetch("/.well-known/did.json", { cache: "no-cache" })).json(), out = [];
    const from = typeof record.issuer === "object" ? record.issuer?.id : record.issuer;
    if (from !== issuer.id) return [[false, `This record names another issuer: ${String(from).slice(0, 120)}.`]];
    out.push([true, `Issued by ${issuer.id}.`]);
    if (!(await signed(record, issuer))) return [...out, [false, "The signature does not match the content. Something was changed."]];
    out.push([true, "The signature matches. Nothing was changed."]);
    const now = new Date().toISOString();
    out.push(record.validUntil > now ? [true, `It counts until ${day(record.validUntil)}.`] : [false, `It counted until ${day(record.validUntil)}.`]);
    const gone = await withdrawn(record, issuer);
    out.push([!gone, gone ? "The academy has withdrawn it." : "It has not been withdrawn."]);
    if (record.credentialSubject.agentBuild) out.push([true, `It counts only for the build ${record.credentialSubject.agentBuild}.`]);
    return out;
  }

  async function show(place, work) {
    place.replaceChildren(h("p", {}, "Checking"));
    let lines;
    try { lines = await check(await work()); } catch (problem) {
      const old = problem.name === "NotSupportedError" || typeof DecompressionStream === "undefined";
      lines = [[false, old ? "This browser cannot check the signature. Use a newer one, or the tool on the page about the exam." : problem instanceof SyntaxError ? "This is not a complete record. Paste the whole file." : "The check could not be finished. Try again in a moment."]];
    }
    const good = lines.every(([ok]) => ok);
    place.replaceChildren(h("p", { class: `state ${good ? "good" : "bad"}` }, icon(good ? "check" : "stop"), good ? "Everything matches" : "This does not hold"),
      h("ul", { class: "checks" }, lines.map(([ok, text]) => h("li", { class: ok ? "good" : "bad" }, icon(ok ? "check" : "stop"), h("span", {}, text)))));
  }

  const card = $("[data-credential]");
  if (card) {
    const button = $("[data-check]", card);
    button.hidden = false;
    button.addEventListener("click", () => { button.hidden = true; show($("[role=status]", card), async () => (await fetch(card.dataset.credential, { cache: "no-cache" })).json()); });
  }
  $("[data-verify]")?.addEventListener("submit", (event) => {
    event.preventDefault();
    const text = event.target.record.value;
    show($("[role=status]", event.target), async () => { const record = JSON.parse(text); if (!record || !record.proof || !record.credentialSubject) throw new SyntaxError("incomplete"); return record; });
  });
  $("[data-goto]")?.addEventListener("submit", (event) => {
    event.preventDefault();
    const number = event.target.number.value.trim().match(/([0-9a-f]{24})(?:\.json)?\/?$/)?.[1];
    if (number) location.assign(`/c/${number}`); else $("[role=status]", event.target).textContent = "That is no certificate number. It has 24 letters and digits.";
  });
}
