export type LogFields = Record<string, string | number | boolean | null>;

export function log(level: "info" | "warn" | "error", message: string, fields?: LogFields): void {
  const extra = fields ? ` ${JSON.stringify(fields)}` : "";
  const line = `${new Date().toISOString()} ${level} ${message}${extra}`;
  if (level === "error") {
    console.error(line);
    return;
  }
  console.log(line);
}
