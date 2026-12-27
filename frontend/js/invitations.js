import { state } from "./state.js";
import { api } from "./http.js";
import {
  el,
  box,
  button,
  field,
  form,
  modal,
  notice,
  close,
} from "./dialogs.js";
import { role, home, path, write } from "./boards.js";
import { logout } from "./auth.js";
export function inbox(items) {
  const section = el("section");
  section.append(
    box(el("h2", "Invitaciones"), button("Cambiar de cuenta", logout, "link")),
  );
  if (!items.length) section.append(el("p", "Sin invitaciones pendientes."));
  for (const i of items) {
    const decide = async (action) => {
      await api("/me/invitations/" + i.id + "/" + action, "POST");
      await home();
    };
    section.append(
      box(
        el("strong", i.board_name),
        el(
          "span",
          i.inviter_name +
            " · Vence " +
            new Date(i.expires_at).toLocaleString("es-MX"),
        ),
        button("Aceptar", () => decide("accept"), "primary"),
        button("Rechazar", () => decide("reject")),
      ),
    );
  }
  return section;
}
export async function people() {
  const b = state.board,
    owner = b.role === "owner",
    list = el("section");
  for (const m of b.members) {
    const row = box(el("span", m.name + " · " + role(m.role)));
    if (m.role !== "owner" && (owner || m.id === state.user.id))
      row.append(
        button(
          owner ? "Retirar" : "Salir",
          async () => {
            if (
              !confirm("¿Retirar a " + m.name + " y quitar sus asignaciones?")
            )
              return;
            if (owner) return write("/members/" + m.id, "DELETE");
            await api(
              path() + "/members/" + m.id,
              "DELETE",
              undefined,
              b.revision,
            );
            await home();
          },
          "danger",
        ),
      );
    list.append(row);
  }
  if (owner) {
    const items = await api(path() + "/invitations");
    const email = field("Correo", "email", "", 254);
    const change = async (route, method, data) => {
      await api(path() + "/invitations" + route, method, data);
      close();
      await people();
      notice("Bandeja actualizada.");
    };
    list.append(
      el("h3", "Invitaciones"),
      form([email], "Invitar", () =>
        change("", "POST", { email: email.input.value }),
      ),
    );
    const names = {
      pending: "Pendiente",
      accepted: "Aceptada",
      rejected: "Rechazada",
      revoked: "Revocada",
      expired: "Vencida",
      failed: "Falló el envío",
      sent: "Enviada",
      queued: "En cola",
    };
    for (const i of items) {
      const row = box(
        el(
          "span",
          i.email + " · " + names[i.status] + " · " + names[i.delivery],
        ),
      );
      if (i.status === "pending")
        row.append(
          button("Reenviar", () => change("/" + i.id + "/resend", "POST")),
          button("Revocar", () => change("/" + i.id, "DELETE")),
        );
      list.append(row);
    }
  }
  modal("Miembros", list);
}
