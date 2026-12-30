import { cp, mkdir, writeFile } from "node:fs/promises";
const raw = (process.env.NIMBUS_API_BASE || "").replace(/\/$/, "");
if (!raw || !/^https:\/\/[a-zA-Z0-9.-]+(?::\d+)?$/.test(raw)) {
  throw new Error("Set NIMBUS_API_BASE to the HTTPS origin of the deployed backend.");
}
await mkdir("public", { recursive: true });
await cp("web", "public", { recursive: true });
await writeFile("public/runtime.js", "window.NIMBUS_API_BASE = " + JSON.stringify(raw) + ";\n");
console.log("Built static console for " + raw);
