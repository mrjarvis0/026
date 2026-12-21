// A row of boxes joined by thin lines. Dashed box = nothing found. A small dot travels a line only when both ends are real (spec section 7).
import { html } from "../vendor/htm-preact.js";

export const FlowRow = ({ boxes }) => html`<div class="flow">
  ${boxes.map((b, i) => html`${i ? html`<i class=${"edge" + (!b.dashed && !boxes[i - 1].dashed ? " moving" : "")} aria-hidden="true"></i>` : ""}
    <div class="fcol"><div class=${"fbox" + (b.dashed ? " dashed" : "")}><b>${b.label}</b><span>${b.detail}</span></div>
      <div class="facts">${b.facts && b.facts.length ? b.facts.map((f) => html`<div>${f}</div>`) : html`<div class="mist">not measured</div>`}</div></div>`)}
</div>`;
