import { dialog, state } from "./state.js";
export function el(tag, text = "", cls = "") {
  const node = document.createElement(tag);
  node.className = cls;
  node.textContent = text;
  return node;
}
export function box(...children) {
  const x = el("div", "", "row");
  x.append(...children);
  return x;
}
export function button(text, action, cls = "") {
  const x = el("button", text, cls);
  x.type = "button";
  x.onclick = action;
  return x;
}
export function field(label, type = "text", value = "", max = 100) {
  const x = el("label", label),
    input = el(type === "textarea" ? "textarea" : "input");
  if (type !== "textarea") input.type = type;
  input.value = value ?? "";
  input.maxLength = max;
  input.required = true;
  x.append(input);
  x.input = input;
  return x;
}
export function select(label, options, value) {
  const x = el("label", label),
    input = el("select");
  for (const [id, name] of options) input.add(new Option(name, id));
  if (value != null) input.value = value;
  x.append(input);
  x.input = input;
  return x;
}
export function form(children, submit, action) {
  const x = el("form"),
    save = el("button", submit, "primary");
  x.append(...children, save);
  x.onsubmit = async (e) => {
    e.preventDefault();
    save.disabled = true;
    try {
      await action();
    } finally {
      save.disabled = false;
    }
  };
  return x;
}
export function notice(message = "", ...actions) {
  const node = dialog.open
    ? dialog.querySelector("[role=status]")
    : document.querySelector("#status");
  node.replaceChildren(message, ...actions);
  if (dialog.open && message) node.scrollIntoView({ block: "nearest" });
}
let dirty = false;
export function close() {
  dialog.close();
  dialog.replaceChildren();
  dirty = false;
}
export function cancel() {
  if (!dirty || confirm("¿Descartar cambios sin guardar?")) close();
}
dialog.oncancel = (e) => {
  e.preventDefault();
  cancel();
};
dialog.oninput = () => (dirty = true);
export function modal(title, ...children) {
  const h = el("h2", title);
  h.id = "dialogTitle";
  const message = el("div");
  message.role = "status";
  dialog.replaceChildren(
    box(h, button("Cancelar", cancel)),
    message,
    ...children,
  );
  dirty = false;
  dialog.dataset.revision = state.board?.revision ?? "";
  dialog.showModal();
}
window.onunhandledrejection = (e) => {
  e.preventDefault();
  if (e.reason?.name !== "AbortError")
    notice(e.reason?.message || "No se pudo completar la acción.");
};
