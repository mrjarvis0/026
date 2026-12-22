// The only bridge between the page and the machine. The page cannot read files or run programs itself.
const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("api", {
  get: (name, args) => ipcRenderer.invoke("data:get", name, args),
  reveal: (relPath) => ipcRenderer.invoke("open:reveal", relPath), // shows a file inside the repo in Explorer
  klines: (symbol, tf) => ipcRenderer.invoke("klines:get", symbol, tf), // public Binance candles, main process fetches
  selectCoin: (symbol) => ipcRenderer.invoke("coin:select", symbol), // asks A005 to stream this coin in full (not an order)
  journalAdd: (trade) => ipcRenderer.invoke("journal:add", trade), // records a trade the operator did himself; never an order
  skipBoot: () => ipcRenderer.invoke("boot:skip"), // the Skip button on the boot screen
  prefs: { get: (key) => ipcRenderer.invoke("prefs:get", key), set: (key, value) => ipcRenderer.invoke("prefs:set", key, value) },
});
