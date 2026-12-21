// The five states every widget has (+ loading). No blank panel: an unknown state or a missing branch shows the error branch.
import { html } from "../vendor/htm-preact.js";

export const view = (state, map) => (map[state] !== undefined ? map[state] : map.error);

export const Loading = () => html`<div class="loading" role="status" aria-label="Loading"><i></i><i></i><i></i><i></i><i></i><i></i></div>`;
export const Empty = ({ text, action }) => html`<div class="slot empty">${text}${action ? html` <b>${action}</b>` : ""}</div>`;
export const NotBuilt = ({ reason }) => html`<div class="slot notbuilt"><span class="amber">Not built:</span> ${reason}</div>`;
export const ErrorBox = ({ what, source, next }) => html`<div class="slot err" role="alert"><b>${what}</b> <span class="mist">Source: ${source}.</span> ${next}</div>`;
export const Stale = ({ age, children }) => html`<div class="stale"><span class="amber">${age} old</span>${children}</div>`;
