import { state, main, header, dialog } from "./state.js";
import { brand, logout } from "./auth.js";
import { api } from "./http.js";
import {
  el,
  box,
  button,
  field,
  form,
  select,
  notice,
  modal,
  close,
} from "./dialogs.js";
import { inbox, people } from "./invitations.js";
import { filters, lane, archive } from "./cards.js";
export const role = (r) => (r === "owner" ? "Propietario" : "Miembro");
function navigate() {
  document.querySelectorAll("dialog.preview").forEach((p) => p.remove());
  state.epoch++;
  state.board = null;
  state.filters = {};
  close();
  notice();
  brand();
  header.append(
    button("Inicio", home),
    el("span", state.user.name),
    button("Cerrar sesión", logout),
  );
  main.replaceChildren(el("p", "Cargando…"));
}
export async function home() {
  navigate();
  const [boards, invites] = await Promise.all([
    api("/boards"),
    api("/me/invitations"),
  ]);
  state.boards = boards;
  const page = el("section", "", "home");
  page.append(el("small", "TU ESPACIO"), el("h1", "Mis tableros"));
  for (const kind of ["personal", "team"]) {
    const group = el("div", "", "grid");
    page.append(box(el("h2", kind === "team" ? "Equipos" : "Personal")), group);
    for (const b of boards.filter((b) => b.kind === kind)) {
      const card = button(b.name, () => openBoard(b.id), "tile " + kind);
      card.append(el("small", role(b.role) + "  ↗"));
      group.append(card);
    }
    if (kind === "team")
      group.append(
        button(
          "+ Crear equipo",
          () =>
            named("Crear equipo", "", async (name) => {
              const b = await api("/boards", "POST", { name });
              state.boards.push(b);
              await openBoard(b.id);
            }),
          "tile dashed",
        ),
      );
  }
  page.append(inbox(invites));
  main.replaceChildren(page);
}
function named(title, value, action, max = 100) {
  const name = field("Nombre", "text", value, max);
  modal(
    title,
    form([name], "Guardar", () => action(name.input.value)),
  );
}
export async function openBoard(id) {
  navigate();
  try {
    state.board = await api("/boards/" + id);
    render();
  } catch (e) {
    if (e.status === 404) await lost();
    else throw e;
  }
}
async function lost() {
  await home();
  notice("Ya no tienes acceso a ese tablero.");
}
export const path = () => "/boards/" + state.board.id;
let sequence = 0;
export async function refresh() {
  const n = ++sequence;
  const b = await api(path());
  if (n !== sequence || b.revision < state.board.revision) return;
  state.board = b;
  render();
}
export async function write(route, method = "POST", data, done = close) {
  if (state.busy) return;
  state.busy = true;
  try {
    const result = await api(
      path() + route,
      method,
      data,
      dialog.open ? Number(dialog.dataset.revision) : state.board.revision,
    );
    await refresh();
    dialog.dataset.revision = state.board.revision;
    notice();
    done(result);
  } catch (e) {
    if (e.code === "STALE_BOARD") {
      await refresh();
      dialog.dataset.revision = state.board.revision;
      notice(
        "El tablero cambió. Se conserva tu borrador. Revisa el tablero actualizado antes de volver a guardar.",
        button("Ver cambios", () => {
          const info = el("div");
          for (const c of state.board.columns)
            info.append(
              el("h3", c.name),
              ...c.tasks.map((t) => el("p", t.title + " · " + t.description)),
            );
          modalPreview(info);
        }),
      );
    } else if (e.status === 404) {
      notice("El recurso ya no está disponible.");
      await check();
    } else throw e;
  } finally {
    state.busy = false;
  }
}
function modalPreview(info) {
  const p = el("dialog", "", "preview");
  p.append(
    button("Volver", () => p.close()),
    info,
  );
  p.onclose = () => p.remove();
  document.body.append(p);
  p.showModal();
}
export function columnSettings(c) {
  const b = state.board;
  const name = field("Nombre", "text", c.name, 60);
  const pos = select(
    "Posición",
    b.columns.map((_, i) => [i, i + 1]),
    c.position,
  );
  const route = "/columns/" + c.id;
  const controls = [
    form([name, pos], "Guardar", () =>
      write(route, "PATCH", {
        name: name.input.value,
        position: +pos.input.value,
      }),
    ),
  ];
  if (!c.is_done) {
    controls.push(
      button("Marcar como final", () => {
        const count =
          c.tasks.length + b.columns.find((v) => v.is_done).tasks.length;
        if (confirm(count + " tareas cambiarán de estado. ¿Continuar?"))
          return write(route, "PATCH", { is_done: true });
      }),
      button(
        "Eliminar columna",
        () => {
          if (confirm("¿Eliminar esta columna vacía?"))
            return write(route, "DELETE");
        },
        "danger",
      ),
    );
  }
  modal("Editar columna", ...controls);
}
function render() {
  const b = state.board,
    owner = b.role === "owner",
    team = b.kind === "team";
  const old = document.querySelector(".lane"),
    scroll = old?.scrollLeft || 0;
  const switcher = select(
    "Tablero",
    state.boards.map((v) => [v.id, v.id === b.id ? b.name : v.name]),
    b.id,
  );
  switcher.input.onchange = () => openBoard(switcher.input.value);
  const tools = box(switcher, button("Archivo", archive));
  if (team) tools.append(button("Miembros · " + b.members.length, people));
  if (owner && team)
    tools.append(
      button("Renombrar", () =>
        named("Renombrar equipo", b.name, (name) =>
          write("", "PATCH", { name }),
        ),
      ),
    );
  if (owner)
    tools.append(
      button(
        "+ Columna",
        () =>
          named(
            "Crear columna",
            "",
            (name) => write("/columns", "POST", { name }),
            60,
          ),
        "primary",
      ),
    );
  main.replaceChildren(box(el("h1", b.name), tools), filters(), lane());
  document.querySelector(".lane").scrollLeft = scroll;
}
let offline = false;
async function check() {
  if (!state.board || document.hidden) return;
  try {
    const { revision } = await api(path() + "/revision");
    if (offline) {
      notice();
      offline = false;
    }
    if (revision !== state.board.revision) {
      if (dialog.open)
        notice("Hay cambios externos. Tu borrador está protegido.");
      await refresh();
    }
  } catch (e) {
    if (e.status === 404) await lost();
    else if (e.name !== "AbortError" && state.board) {
      offline = true;
      notice("Sin conexión. Volveremos a consultar el tablero.");
    }
  }
}
setInterval(() => {
  if (!state.busy) check();
}, 10000);
document.addEventListener("visibilitychange", () => {
  if (!state.busy) check();
});
