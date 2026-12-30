importScripts("./runtime/pyodide.js");
async function boot() {
  const py = await loadPyodide({
    indexURL: new URL("./runtime/", self.location.href).href,
  });
  await Promise.all([
    py.loadPackage([
      "fastapi",
      "python-dateutil",
      "httpcore",
      "h11",
      "certifi",
      "idna",
      "typing-extensions",
    ]),
    ...[
      "optimizer_backend.py",
      "app.py",
      "classification.py",
      "reconcile.py",
      "billing.py",
      "imports.py",
      "cash_replay.py",
      "solver.py",
      "planning.py",
      "dispatch.py",
      "cards.json",
      "travel.json",
      "reviews.json",
    ].map(async (file) => {
      const r = await fetch("./" + file);
      if (!r.ok) throw Error(file);
      py.FS.writeFile(file, await r.text());
    }),
  ]);
  py.runPython("from dispatch import invoke");
  return { py, invoke: py.globals.get("invoke") };
}
const ready = boot();
let optimizer;
self.onmessage = async ({ data: { id, path, body } }) => {
  try {
    const { py, invoke } = await ready;
    if (["optimize", "insights", "reconcile"].includes(path))
      await (optimizer ??= py.loadPackage("highspy"));
    const result = invoke(path, body);
    postMessage({ id, result });
  } catch (e) {
    console.error(String(e));
    postMessage({
      id,
      result: JSON.stringify([
        500,
        { detail: "Unable to load the browser engine. Reload and try again." },
      ]),
    });
  }
};
