// Solo memoria de la pestaña. Cada navegación invalida solicitudes anteriores.
export const state = {
  epoch: 0,
  token: null,
  user: null,
  board: null,
  boards: [],
  filters: {},
  busy: false,
};
export const main = document.querySelector("main"),
  header = document.querySelector("header"),
  dialog = document.querySelector("dialog");
export function clear() {
  Object.assign(state, {
    epoch: state.epoch + 1,
    token: null,
    user: null,
    board: null,
    boards: [],
    filters: {},
  });
  document.querySelectorAll("dialog.preview").forEach((p) => p.remove());
  dialog.close();
  dialog.replaceChildren();
  main.replaceChildren();
  header.replaceChildren();
}
