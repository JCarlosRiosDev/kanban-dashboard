import { API_BASE_URL } from "./config.js";
import { state, clear } from "./state.js";
export async function api(path, method = "GET", body, revision) {
  const { epoch, token } = state,
    headers = {};
  if (token) headers.Authorization = "Bearer " + token;
  if (body) headers["Content-Type"] = "application/json";
  if (revision) headers["X-Board-Revision"] = revision;
  let response, data;
  try {
    response = await fetch(API_BASE_URL + path, {
      method,
      headers,
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(12000),
    });
    if (response.status !== 204) data = await response.json();
  } catch {
    if (epoch === state.epoch)
      throw Error("Sin conexión. Comprueba el estado antes de reintentar.");
  }
  if (epoch !== state.epoch) throw new DOMException("", "AbortError");
  if (response.status === 401 && token) {
    clear();
    window.dispatchEvent(new Event("expired"));
  }
  if (!response.ok)
    throw Object.assign(
      Error(data?.error?.message || "Servicio no disponible."),
      { status: response.status, code: data?.error?.code },
    );
  return data;
}
