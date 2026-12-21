import { html } from "../vendor/htm-preact.js";
import { NotBuilt } from "../lib/states.js";

// Not built is shown, not faked (spec honesty rule 7). Each real screen replaces its entry in app.js.
export const placeholder = (title, reason) => () => html`<main class="screen"><h1>${title}</h1><${NotBuilt} reason=${reason} /></main>`;
