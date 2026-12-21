// The only bridge between the page and the machine. The page cannot read files or run programs itself.
const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("api", {
  get: (name, args) => ipcRenderer.invoke("data:get", name, args),
  prefs: { get: (key) => ipcRenderer.invoke("prefs:get", key), set: (key, value) => ipcRenderer.invoke("prefs:set", key, value) },
});
