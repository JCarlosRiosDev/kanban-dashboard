import { state, dialog } from "./state.js";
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
import { api } from "./http.js";
import { path, columnSettings, write } from "./boards.js";
import { today, due, matches } from "./filters.js";
const priorities = { low: "Baja", medium: "Media", high: "Alta" };
const owners = () => state.board.members.map((m) => [m.id, m.name]);
const options = () => state.board.columns.map((c) => [c.id, c.name]);
const filtered = () => Object.values(state.filters).some(Boolean);
const route = (t) => "/tasks/" + t.id;
export function filters() {
  const f = state.filters,
    controls = {
      text: field("Buscar", "search", f.text, 200),
      priority: select(
        "Prioridad",
        [["", "Todas"], ...Object.entries(priorities)],
        f.priority,
      ),
      date: select(
        "Vencimiento",
        [
          ["", "Cualquiera"],
          ["late", "Vencida"],
          ["today", "Hoy"],
          ["none", "Sin fecha"],
        ],
        f.date,
      ),
    };
  if (state.board.kind === "team")
    controls.owner = select(
      "Responsable",
      [["", "Todos"], ["none", "Sin asignar"], ...owners()],
      f.owner,
    );
  const bar = box(
    ...Object.values(controls),
    button("Limpiar", () => {
      state.filters = {};
      bar.replaceWith(filters());
      document.querySelector(".workspace").replaceWith(lane());
    }),
  );
  for (const [k, v] of Object.entries(controls))
    v.input.oninput = () => {
      f[k] = v.input.value;
      document.querySelector(".workspace").replaceWith(lane());
    };
  bar.classList.add("filters");
  return bar;
}
function confirmDone(t, c) {
  return (
    !c.is_done ||
    !t.subtasks.some((s) => !s.completed) ||
    confirm("Hay subtareas pendientes. ¿Continuar a la columna final?")
  );
}
function move(t, c, position) {
  if (confirmDone(t, c))
    return write(route(t) + "/move", "POST", { column_id: c.id, position });
}
function moving(t) {
  const dest = select("Columna", options(), t.column_id),
    position = select("Posición", []);
  const update = () => {
    const c = state.board.columns.find((c) => c.id === dest.input.value);
    const last = c.tasks.filter((v) => v.id !== t.id).length;
    position.input.replaceChildren();
    for (let i = filtered() ? last : 0; i <= last; i++)
      position.input.add(
        new Option(i === last ? "Al final" : String(i + 1), i),
      );
    position.input.value = last;
  };
  dest.input.onchange = update;
  update();
  modal(
    "Mover a",
    form([dest, position], "Mover", () =>
      move(
        t,
        state.board.columns.find((c) => c.id === dest.input.value),
        +position.input.value,
      ),
    ),
  );
}
function card(t, c, now) {
  const node = el("article");
  node.draggable = !filtered();
  node.ondragstart = (e) => e.dataTransfer.setData("text/plain", t.id);
  const title = button(t.title, () => detail(c, t), "title");
  const meta = box(el("span", priorities[t.priority], "chip " + t.priority));
  const status = due(t, c, now);
  if (t.due_date)
    meta.append(
      el(
        "span",
        ({ today: "Hoy · ", late: "Vencida · " }[status] || "") + t.due_date,
        status,
      ),
    );
  if (t.subtasks.length)
    meta.append(
      el(
        "span",
        "✓ " +
          t.subtasks.filter((s) => s.completed).length +
          "/" +
          t.subtasks.length,
      ),
    );
  const name = state.board.members.find((m) => m.id === t.assignee_id)?.name;
  if (name) {
    const avatar = el(
      "span",
      name
        .split(/\s+/)
        .slice(0, 2)
        .map((v) => v[0])
        .join("")
        .toUpperCase(),
      "avatar",
    );
    avatar.title = name;
    avatar.setAttribute("aria-label", name);
    meta.append(avatar);
  }
  node.append(
    title,
    meta,
    button("Mover a", () => moving(t), "link"),
  );
  return node;
}
export function lane() {
  const wrapper = el("section", "", "workspace"),
    rail = el("div", "", "lane"),
    now = today();
  rail.tabIndex = 0;
  rail.setAttribute("aria-label", "Columnas");
  let shown = 0;
  for (const c of state.board.columns) {
    const col = el("section", "", "column");
    const tasks = c.tasks.filter((t) => matches(t, c, state.filters, now));
    shown += tasks.length;
    const head = box(
      el("h2", (c.is_done ? "✓ " : "") + c.name),
      el("span", String(tasks.length), "count"),
    );
    if (state.board.role === "owner") {
      const settings = button("•••", () => columnSettings(c), "link");
      settings.setAttribute("aria-label", "Editar columna " + c.name);
      head.append(settings);
    }
    col.append(
      head,
      ...tasks.map((t) => card(t, c, now)),
      button("+ Agregar tarea", () => detail(c), "add"),
    );
    if (!filtered()) {
      col.ondragover = (e) => {
        e.preventDefault();
        col.classList.add("over");
      };
      col.ondragleave = () => col.classList.remove("over");
      col.ondrop = (e) => {
        e.preventDefault();
        col.classList.remove("over");
        const id = e.dataTransfer.getData("text/plain");
        const t = state.board.columns
          .flatMap((v) => v.tasks)
          .find((v) => v.id === id);
        if (!t) return;
        const position = [...col.querySelectorAll("article")].filter(
          (node, i) =>
            c.tasks[i].id !== id &&
            node.getBoundingClientRect().top + node.offsetHeight / 2 <
              e.clientY,
        ).length;
        return move(t, c, position);
      };
    }
    rail.append(col);
  }
  if (!shown)
    wrapper.append(
      el(
        "p",
        filtered()
          ? "Sin coincidencias."
          : "Aún no hay tareas. Agrega la primera en una columna.",
      ),
    );
  wrapper.append(rail);
  return wrapper;
}
function detail(c, t) {
  const title = field("Título", "text", t?.title, 200),
    description = field("Descripción", "textarea", t?.description, 5000),
    date = field("Fecha límite", "date", t?.due_date),
    priority = select(
      "Prioridad",
      Object.entries(priorities),
      t?.priority || "medium",
    );
  description.input.required = date.input.required = false;
  const fields = [title, description, box(date, priority)];
  const owner = select(
    "Responsable",
    [["", "Sin asignar"], ...owners()],
    t?.assignee_id,
  );
  if (state.board.kind === "team") fields.push(owner);
  const edit = form(fields, "Guardar", () => {
    const values = {
      title: title.input.value,
      description: description.input.value,
      priority: priority.input.value,
      due_date: date.input.value || null,
      assignee_id: owner.input.value || null,
    };
    if (!t) return write("/tasks", "POST", { ...values, column_id: c.id });
    const changes = Object.fromEntries(
      Object.entries(values).filter(([k, v]) => v !== t[k]),
    );
    return Object.keys(changes).length
      ? write(route(t), "PATCH", changes)
      : close();
  });
  modal(t ? "Detalle de tarea" : "Nueva tarea", edit);
  if (!t) return;
  const author =
    state.board.members.find((m) => m.id === t.creator_id)?.name ||
    t.creator_id;
  dialog.append(
    el(
      "p",
      "Creó " +
        author +
        " · " +
        new Date(t.created_at).toLocaleString("es-MX") +
        " · Actualizada " +
        new Date(t.updated_at).toLocaleString("es-MX"),
    ),
  );
  const subs = el("section");
  const drafts = new Map();
  function draw() {
    const latest = state.board.columns
      .flatMap((v) => v.tasks)
      .find((v) => v.id === t.id);
    if (!latest) return;
    subs.replaceChildren(el("h3", "Subtareas"));
    for (const s of latest.subtasks) {
      const check = field("Hecha", "checkbox"),
        name = field("Subtarea", "text", s.title, 200);
      name.input.value = drafts.get(s.id) ?? s.title;
      name.input.oninput = () => drafts.set(s.id, name.input.value);
      check.input.checked = s.completed;
      const url = route(t) + "/subtasks/" + s.id;
      check.input.onchange = () =>
        write(url, "PATCH", { completed: check.input.checked }, draw);
      subs.append(
        form(
          [
            box(check, name),
            button(
              "Eliminar",
              () => write(url, "DELETE", undefined, draw),
              "danger",
            ),
          ],
          "Actualizar",
          () =>
            write(url, "PATCH", { title: name.input.value }, () => {
              drafts.delete(s.id);
              draw();
            }),
        ),
      );
    }
    const next = field("Nueva subtarea", "text", drafts.get("next") ?? "", 200);
    next.input.oninput = () => drafts.set("next", next.input.value);
    subs.append(
      form([next], "Agregar subtarea", () =>
        write(
          route(t) + "/subtasks",
          "POST",
          { title: next.input.value },
          () => {
            drafts.delete("next");
            draw();
          },
        ),
      ),
    );
  }
  draw();
  dialog.append(
    subs,
    button(
      "Archivar",
      () => {
        if (
          !confirm(
            "¿Archivar la tarea guardada y descartar cambios pendientes?",
          )
        )
          return;
        return write(route(t) + "/archive", "POST", undefined, () => {
          close();
          notice(
            "Tarea archivada.",
            button("Deshacer", () =>
              write(route(t) + "/restore", "POST", { column_id: c.id }, () =>
                notice(),
              ),
            ),
          );
        });
      },
      "danger",
    ),
  );
}
export async function archive() {
  const items = await api(path() + "/archive");
  const list = el("section", items.length ? "" : "No hay tareas archivadas.");
  for (const t of items) {
    const dest = select("Restaurar en", options());
    list.append(
      el("h3", t.title),
      form([dest], "Restaurar", () => {
        if (
          confirmDone(
            t,
            state.board.columns.find((c) => c.id === dest.input.value),
          )
        )
          return write(route(t) + "/restore", "POST", {
            column_id: dest.input.value,
          });
      }),
    );
  }
  modal("Archivo", list);
}
