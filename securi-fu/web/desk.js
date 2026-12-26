"use strict";
/* Securi Fu · forms and buttons for the signed-in pages. */
{
  const { $, h, memory } = window.House;
  const plural = (count, one, many) => `${count} ${count === 1 ? one : many}`;
  const section = (title, ...kids) => h("section", { class: "part" }, title ? h("h2", {}, title) : null, kids);
  const field = (label, input, hint) => h("label", {}, h("span", {}, label), input, hint ? h("small", {}, hint) : null);

  /** Steps that need a fresh sign-in say so in their first words. */
  const old = (problem) => problem.message.startsWith("Sign in again");

  /** Say what went wrong, with a button for a fresh sign-in if that is what it takes. */
  function complain(place, problem) {
    place.className = "status bad";
    place.replaceChildren(problem.message);
    if (old(problem)) place.append(" ", h("button", { type: "button", class: "btn quiet", onclick: () => { memory.write("next", location.pathname + location.hash); location.assign("/app?again"); } }, "Sign in again"));
  }

  /** A form that says what went wrong next to its own button. */
  function form(kids, label, work, kind = "") {
    const status = h("p", { class: "status", role: "status" }), submit = h("button", { type: "submit", class: `btn ${kind}` }, label);
    return h("form", { class: "stack", onsubmit: async (event) => {
      event.preventDefault();
      if (submit.disabled) return;
      submit.disabled = true;
      status.replaceChildren();
      try { await work(Object.fromEntries(new FormData(event.target)), event.target, status); } catch (problem) { complain(status, problem); } finally { submit.disabled = false; }
    } }, kids, h("p", { class: "go" }, submit), status);
  }

  /** One button that does one thing. */
  function press(label, work, kind = "quiet") {
    const button = h("button", { type: "button", class: `btn ${kind}`, onclick: async () => {
      button.disabled = true;
      button.parentElement.querySelector(".status")?.remove();
      try { await work(); } catch (problem) { const status = h("p", { class: "status", role: "alert" }); complain(status, problem); button.after(status); } finally { button.disabled = false; }
    } }, label);
    return button;
  }

  /** For steps that cannot be undone: the button asks once more, in its own place. */
  function sure(label, question, yes, work) {
    const place = h("span", { class: "sure" });
    const calm = () => place.replaceChildren(h("button", { type: "button", class: "btn quiet", onclick: () => {
      place.replaceChildren(h("span", {}, question), press(yes, work, "danger"), h("button", { type: "button", class: "btn quiet", onclick: calm }, "Keep it"));
      $("button", place).focus();
    } }, label));
    calm();
    return place;
  }

  /** Text to copy. */
  function code(text, label) {
    const pre = h("pre", { tabIndex: 0, "aria-label": label }, h("code", {}, text));
    const button = h("button", { type: "button", class: "copy", "aria-label": `Copy: ${label}`, onclick: async () => { try { await navigator.clipboard.writeText(text); button.textContent = "Copied"; } catch { button.textContent = "Select it by hand"; } } }, "Copy");
    return h("div", { class: "code" }, pre, button);
  }

  window.Desk = { old, complain, form, press, sure, field, section, code, plural };
}
