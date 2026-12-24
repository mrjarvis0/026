// The only bridge between the page and the machine. The page cannot read files or run programs itself.
const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("api", {
  get: (name, args) => ipcRenderer.invoke("data:get", name, args),
  reveal: (relPath) => ipcRenderer.invoke("open:reveal", relPath), // shows a file inside the repo in Explorer
  klines: (symbol, tf, market, before) => ipcRenderer.invoke("klines:get", symbol, tf, market, before), // public candles: Binance for coins, Yahoo for stocks and currencies; the main process fetches
  quotes: (market, extra) => ipcRenderer.invoke("quotes:get", market, extra), // last prices of the stock or currency list
  results: (symbol) => ipcRenderer.invoke("results:get", symbol), // a company's quarterly results: SEC filings, or Yahoo's table
  alerts: { list: () => ipcRenderer.invoke("alerts:list"), add: (a) => ipcRenderer.invoke("alerts:add", a), remove: (id) => ipcRenderer.invoke("alerts:remove", id) }, // price alerts
  watch: (symbol, tf, market) => ipcRenderer.invoke("stream:watch", symbol, tf, market), // live book, trades and candle of one coin, or the live prices of the stock or currency list
  unwatch: () => ipcRenderer.invoke("stream:stop"),
  onStream: (cb) => { ipcRenderer.on("stream:data", (_e, m) => cb(m)); },
  bot: (name) => ipcRenderer.invoke("bot:act", name), // T01's PAPER bot: start, stop, emergency, resume; nothing else exists
  selectCoin: (symbol) => ipcRenderer.invoke("coin:select", symbol), // asks A005 to stream this coin in full (not an order)
  journalAdd: (trade) => ipcRenderer.invoke("journal:add", trade), // records a trade the operator did himself; never an order
  skipBoot: () => ipcRenderer.invoke("boot:skip"), // the Skip button on the boot screen
  prefs: { get: (key) => ipcRenderer.invoke("prefs:get", key), set: (key, value) => ipcRenderer.invoke("prefs:set", key, value) },
});
