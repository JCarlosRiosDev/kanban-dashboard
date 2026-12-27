export function today() {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/Mexico_City",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts();
  return ["year", "month", "day"]
    .map((k) => parts.find((v) => v.type === k).value)
    .join("-");
}
export function due(task, col, now) {
  if (!task.due_date) return "none";
  if (task.due_date === now) return "today";
  if (task.due_date < now && !col.is_done) return "late";
  return "other";
}
export function matches(t, c, f, now) {
  return (
    (!f.text ||
      (t.title + " " + t.description)
        .toLowerCase()
        .includes(f.text.toLowerCase())) &&
    (!f.owner || (t.assignee_id || "none") === f.owner) &&
    (!f.priority || f.priority === t.priority) &&
    (!f.date || due(t, c, now) === f.date)
  );
}
