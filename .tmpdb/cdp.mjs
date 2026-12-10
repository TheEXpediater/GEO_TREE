// Minimal Chrome DevTools Protocol driver for the Module 3.4.9 web verification.
import { writeFileSync } from "node:fs";

const DEBUG = "http://127.0.0.1:9222";

async function wsUrl() {
  const res = await fetch(`${DEBUG}/json/version`);
  const json = await res.json();
  return json.webSocketDebuggerUrl;
}

const socket = new WebSocket(await wsUrl());
await new Promise((resolve, reject) => {
  socket.onopen = resolve;
  socket.onerror = reject;
});

let nextId = 0;
const pending = new Map();
socket.onmessage = (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    const { resolve, reject } = pending.get(message.id);
    pending.delete(message.id);
    if (message.error) reject(new Error(JSON.stringify(message.error)));
    else resolve(message.result);
  }
};

function send(method, params = {}) {
  const id = ++nextId;
  socket.send(JSON.stringify({ id, method, params }));
  return new Promise((resolve, reject) => pending.set(id, { resolve, reject }));
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function evaluate(expression) {
  const result = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description ?? "evaluate failed");
  return result.result.value;
}

async function waitFor(expression, label, timeout = 15000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    if (await evaluate(`Boolean(${expression})`)) return;
    await sleep(250);
  }
  throw new Error(`timed out waiting for ${label}`);
}

async function shot(path) {
  const { data } = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
  writeFileSync(path, Buffer.from(data, "base64"));
}

await send("Page.enable");
await send("Runtime.enable");
await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });

await send("Page.navigate", { url: "http://localhost:5173/login" });
await sleep(2500);

// Sign in as the local Admin.
await evaluate(`
  (() => {
    const set = (el, value) => {
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
      setter.call(el, value);
      el.dispatchEvent(new Event("input", { bubbles: true }));
    };
    const inputs = [...document.querySelectorAll("input")];
    set(inputs[0], "admin@gmail.com");
    set(inputs[1], "vane-local-test-1");
    return inputs.length;
  })()
`);
await sleep(400);
await evaluate(`document.querySelector('button[type="submit"]')?.click()`);
await waitFor(`location.pathname !== "/login"`, "sign-in");
await sleep(1500);

await evaluate(`history.pushState({}, "", "/tags"); window.dispatchEvent(new PopStateEvent("popstate"))`);
await sleep(500);
await send("Page.navigate", { url: "http://localhost:5173/tags" });
await waitFor(`document.querySelector('[data-testid="condition-spotting"]') !== null`, "tags page");
await sleep(800);
await shot("artifacts/validation/module-3.4.9/10-web-tags.png");

// Change the Spotting marker to Berry and save it.
await evaluate(`document.querySelector('[aria-label="Berry for Spotting"]').click()`);
await sleep(300);
await evaluate(`document.querySelector('[data-testid="save-spotting"]').click()`);
await waitFor(
  `document.querySelector('[data-testid="save-spotting"]')?.disabled === true`,
  "save to complete",
);
await sleep(800);
await shot("artifacts/validation/module-3.4.9/11-web-tags-berry-saved.png");

// The tree map picks the same saved colour up.
await send("Page.navigate", { url: "http://localhost:5173/trees/map" });
await waitFor(`document.querySelector("[data-testid=map-count]")?.textContent?.includes("tree")`, "tree map");
await sleep(1500);
await shot("artifacts/validation/module-3.4.9/12-web-tree-map.png");

console.log("web verification complete");
socket.close();
process.exit(0);
