// The only bridge between the page and the machine. The page cannot read files or run programs itself.
const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("api", {
  get: (name, args) => ipcRenderer.invoke("data:get", name, args),
  reveal: (relPath) => ipcRenderer.invoke("open:reveal", relPath), // shows a file inside the repo in Explorer
  prefs: { get: (key) => ipcRenderer.invoke("prefs:get", key), set: (key, value) => ipcRenderer.invoke("prefs:set", key, value) },
});
