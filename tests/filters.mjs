import assert from "node:assert/strict";
import { matches, due } from "../frontend/js/filters.js";
const t = {
  title: "Uno",
  description: "Pendiente",
  due_date: "2026-01-01",
  priority: "high",
  assignee_id: "ana",
};
const now = "2026-01-02",
  f = { text: "PEND", priority: "high", owner: "ana", date: "late" };
assert(matches(t, {}, f, now));
assert(!matches(t, { is_done: true }, f, now));
assert(!matches(t, {}, { ...f, owner: "otro" }, now));
assert(matches(t, {}, {}, now));
assert.equal(due(t, {}, t.due_date), "today");
