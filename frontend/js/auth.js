import { state, main, header, clear } from "./state.js";
import { el, button, field, form, notice } from "./dialogs.js";
import { api } from "./http.js";
import { home } from "./boards.js";
const titles = {
  login: "Iniciar sesión",
  register: "Crear cuenta",
  verify: "Verificar correo",
  reset: "Restablecer contraseña",
  "forgot-password": "Recuperar contraseña",
  "resend-verification": "Reenviar verificación",
};
const fragment = new URLSearchParams(location.hash.slice(1));
history.replaceState(null, "", location.pathname + location.search);
export function brand() {
  const mark = el("strong", "Trazo", "brand");
  header.replaceChildren(mark);
}
export function access(mode = "login") {
  brand();
  notice();
  const pane = el("section", "", "access"),
    fields = [],
    data = {};
  pane.append(
    el("small", "KANBAN  /  ESPACIO DE TRABAJO"),
    el("h1", titles[mode]),
  );
  if (fragment.has("invitaciones"))
    pane.append(
      el(
        "p",
        "Invitaciones pendientes · Ingresa con el correo que recibió la invitación.",
      ),
    );
  function add(key, label, type = "text") {
    const f = field(
      label,
      type,
      "",
      type === "password" ? 128 : type === "email" ? 254 : 100,
    );
    if (type === "password") {
      f.input.minLength = 15;
      f.input.autocomplete =
        mode === "login" ? "current-password" : "new-password";
    }
    fields.push(f);
    data[key] = f.input;
  }
  if (mode === "register") add("name", "Nombre");
  if (!["reset", "verify"].includes(mode)) add("email", "Correo", "email");
  if (["login", "reset", "register"].includes(mode))
    add("password", "Contraseña (mínimo 15 caracteres)", "password");
  if (["register", "reset"].includes(mode))
    add("confirmation", "Confirmar contraseña", "password");
  pane.append(
    form(fields, titles[mode], async () => {
      const body = Object.fromEntries(
        Object.entries(data).map(([k, v]) => [k, v.value]),
      );
      if (data.confirmation && body.password !== body.confirmation)
        return notice("Las contraseñas no coinciden.");
      delete body.confirmation;
      if (["verify", "reset"].includes(mode)) body.token = fragment.get(mode);
      const result = await api(
        "/auth/" + (mode === "reset" ? "reset-password" : mode),
        "POST",
        body,
      );
      if (mode === "login") {
        state.token = result.access_token;
        state.user = result.user;
        return home();
      }
      fragment.delete(mode);
      access();
      notice(result?.message || "Cambio confirmado. Inicia sesión.");
    }),
  );
  for (const k of mode === "login"
    ? ["register", "forgot-password", "resend-verification"]
    : ["login"])
    pane.append(button(titles[k], () => access(k), "link"));
  main.replaceChildren(pane);
}
export async function logout() {
  try {
    await api("/auth/logout", "POST");
  } finally {
    clear();
    access();
  }
}
export function start() {
  window.addEventListener("expired", () => {
    access();
    notice("Sesión vencida. Vuelve a ingresar.");
  });
  access(
    fragment.has("verify")
      ? "verify"
      : fragment.has("reset")
        ? "reset"
        : "login",
  );
}
