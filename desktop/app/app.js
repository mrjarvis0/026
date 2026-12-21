import { html, render, useState, useEffect } from "./vendor/htm-preact.js";
import { DotIcon, Mark026, Wave } from "./lib/dots.js";
import { feedState } from "./lib/age.js";
import { getPref, setPref } from "./lib/prefs.js";
import { placeholder } from "./screens/placeholder.js";
import { EventsScreen } from "./screens/events.js";
import { MarketScreen } from "./screens/market.js";
import { JournalScreen } from "./screens/journal.js";
import { AgentsScreen } from "./screens/agents.js";

export const ROUTES = [["home", "Home"], ["market", "Market"], ["events", "Events"], ["journal", "Journal"], ["agents", "Agents"]];
// Replace an entry when its screen is built (build order: agents, events, market, journal, home).
const SCREENS = {
  home: placeholder("Home", "needs the top-200 flow, stablecoin and top-trader feeds, which do not exist yet."),
  market: MarketScreen,
  events: EventsScreen,
  journal: JournalScreen,
  agents: AgentsScreen,
};

function useRoute() {
  const read = () => location.hash.replace(/^#\//, "") || "";
  const [r, setR] = useState(read());
  useEffect(() => {
    const on = () => setR(read());
    addEventListener("hashchange", on);
    getPref("route", null).then((saved) => { if (saved && !read()) location.hash = "#/" + saved; });
    return () => removeEventListener("hashchange", on);
  }, []);
  const route = ROUTES.some(([id]) => id === r) ? r : "home";
  useEffect(() => { if (r) setPref("route", route); }, [route]);
  return route;
}

// Age comes from the data (as_of), read again every 2 s, never from a "live" flag.
function useFeed() {
  const [s, setS] = useState({ kind: "none", text: "checking feed" });
  useEffect(() => {
    const tick = async () => {
      try { const r = await window.api.get("feed"); setS(r.data ? feedState(r.data.as_of) : { kind: "none", text: "feed unreadable" }); }
      catch { setS({ kind: "none", text: "feed unreadable" }); }
    };
    tick();
    const id = setInterval(tick, 2000);
    return () => clearInterval(id);
  }, []);
  return s;
}

function Bar({ route, feed }) {
  const kind = feed.kind === "live" ? "live" : feed.kind === "none" ? "none" : "stale";
  return html`<header class="bar">
    <a class="logo" href="#/home" aria-label="026 home"><${Mark026} /></a>
    <nav aria-label="Screens">${ROUTES.map(([id, name]) => html`<a href=${"#/" + id} class=${id === route ? "on" : ""} aria-current=${id === route ? "page" : null}><${DotIcon} name=${id} />${name}</a>`)}</nav>
    <div class=${"strip " + kind} role="status"><${Wave} kind=${kind} /><span>${feed.text}</span></div>
    <div class="locked"><${DotIcon} name="lock" size=${2.4} />Real orders locked</div>
  </header>`;
}

function App() {
  const route = useRoute();
  const feed = useFeed();
  const Screen = SCREENS[route];
  return html`<${Bar} route=${route} feed=${feed} /><${Screen} />`;
}

// Motion stops when the window is not focused (and CSS stops it for prefers-reduced-motion).
addEventListener("blur", () => document.body.classList.add("paused"));
addEventListener("focus", () => document.body.classList.remove("paused"));

render(html`<${App} />`, document.getElementById("root"));
