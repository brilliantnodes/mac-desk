import { createClient, createAccount, generatePrivateKey, abi } from "genlayer-js";
import { studionet } from "genlayer-js/chains";
// Studio refuses a write without a fee distribution: writes go through genlayer-js 2 with a fee estimate (as tools/studio.py does).
import { createClient as createWriter, createAccount as createAccountW, encodeExternalMessageFeeParams } from "genlayer-js-studio";
import { studionet as studionetW } from "genlayer-js-studio/chains";
import { TRY_ADDRESS, EXPLORER, REPO } from "./config.js";
import STORIES from "./stories.json";

const params = new URLSearchParams(location.search);
const ADDRESS = params.get("contract") || TRY_ADDRESS;
const POSTS_MESSAGES = new Set(["read", "rule", "rule_appeal", "remark"]);
const PAYOUT_GAS = 100000n, PAYOUT_GAS_PRICE = 1000000000n;
const G = 10n ** 18n;
const PRICE = 2n * G, BOND = G / 5n, ABOND = (3n * G) / 10n;
const WIN = { funding: 3, read: 10, claim: 10, response: 3, ruling: 10, appeal: 3, appeal_ruling: 10, termination: 4 };
const TRY = ["s8", "s2", "s3", "s4", "s5", "s6", "s7"];
const CARVE = { GENERAL_ECONOMY: "EXCLUDED_UNLESS_DISPROPORTIONATE", INDUSTRY_WIDE: "EXCLUDED_UNLESS_DISPROPORTIONATE", LAW_OR_ACCOUNTING: "EXCLUDED_UNLESS_DISPROPORTIONATE", CALAMITY: "EXCLUDED_UNLESS_DISPROPORTIONATE", DEAL_ANNOUNCEMENT: "EXCLUDED" };
const CLAIM_TEXT = "The decline is large, it lasted two quarters, and it is worse than the peers'. The evidence shows its cause.";
const ANSWER_TEXT = "The decline is carved out under the agreement: see the results announcement.";

const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = String(text); return n; };
const link = (href, text) => { const a = el("a", null, text); if (/^https?:\/\//i.test(href) || href.startsWith("./")) { a.href = href; a.target = "_blank"; a.rel = "noopener noreferrer nofollow"; } return a; };
const RPC = studionet.rpcUrls.default.http[0];
const reader = createClient({ chain: studionet });
const store = { get: (k) => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch {} } };

function plain(v) {
  if (v instanceof Map) return Object.fromEntries([...v.entries()].map(([k, x]) => [k, plain(x)]));
  if (Array.isArray(v)) return v.map(plain);
  if (typeof v === "bigint") return Number(v) > Number.MAX_SAFE_INTEGER ? v.toString() : Number(v);
  if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, plain(x)]));
  return v;
}
let readQueue = Promise.resolve();
const read = (functionName, args = [], address = ADDRESS) => {
  const p = readQueue.then(async () => {
    for (let i = 0; ; i++) {
      try { return plain(await reader.readContract({ address, functionName, args })); }
      catch (e) { if (i >= 4 || !/rate limit/i.test(String(e?.message || e))) throw e; await new Promise((r) => setTimeout(r, 1500 * (i + 1))); }
    }
  });
  readQueue = p.catch(() => {});
  return p;
};
const short = (e) => String((e && (e.shortMessage || e.message)) || e).slice(0, 300);
const nowS = () => Math.floor(Date.now() / 1000);
const parseUTC = (s) => Date.parse(s.replace(" ", "T") + ":00Z") / 1000;
const fmtUTC = (t) => new Date(t * 1000).toISOString().slice(0, 16).replace("T", " ");
const hhmm = (s) => new Date(s * 1000).toISOString().slice(11, 16) + " UTC";
const rel = (s) => { const d = s - nowS(); if (d <= 0) return "now"; return d < 90 ? `in ${d} s` : `in ${Math.round(d / 60)} min`; };
const gen = (wei) => { const n = BigInt(wei || 0); const w = n / G; const f = (n % G).toString().padStart(18, "0").replace(/0+$/, ""); return `${w}${f ? "." + f : ""} GEN`; };
const fig = (n) => { const neg = n < 0; const a = Math.abs(n); return `${neg ? "-" : ""}${Math.floor(a / 10)}.${a % 10}`; };
const pct = (bps) => `${bps < 0 ? "-" : bps > 0 ? "+" : ""}${(Math.abs(bps) / 100).toFixed(2)}%`;

// ---------------------------------------------------------------- fees and accounts
async function studioFees(who, functionName, args, value) {
  let e = null;
  if (functionName === "withdraw") {
    e = await who.client.estimateTransactionFees({ messageAllocations: [{ messageType: 0, onAcceptance: false, recipient: who.address, budget: PAYOUT_GAS * PAYOUT_GAS_PRICE, feeParams: encodeExternalMessageFeeParams({ gasLimit: PAYOUT_GAS, maxGasPrice: PAYOUT_GAS_PRICE }) }] });
  } else if (POSTS_MESSAGES.has(functionName)) {
    for (let i = 0; i < 4 && !e; i++) {
      try { e = await who.client.estimateTransactionFeesForWrite({ address: ADDRESS, functionName, args, value: value || 0n }); }
      catch { await new Promise((r) => setTimeout(r, 4000)); }
    }
    if (!e) throw new Error("Could not get Studio's fee estimate for this step; nothing was sent. Try again in a moment.");
  } else {
    e = await who.client.estimateTransactionFees();
  }
  const f = { distribution: e.distribution, feeValue: e.feeValue };
  if (e.messageAllocations) f.messageAllocations = e.messageAllocations;
  return f;
}
const roles = { s: null, b: null };
const LABEL = { s: "Seller", b: "Buyer" };
function tempAccount(role) {
  let key = store.get(`macdesk.temp.${role}`);
  if (!key) { key = generatePrivateKey(); store.set(`macdesk.temp.${role}`, key); }
  const account = createAccount(key);
  roles[role] = { client: createWriter({ chain: studionetW, account: createAccountW(key) }), address: account.address, role };
  $(`${role}-addr`).textContent = account.address;
  refreshBalances();
}
async function faucet(address) {
  const body = `{"jsonrpc":"2.0","id":1,"method":"sim_fundAccount","params":["${address}",20000000000000000000]}`;
  const j = await (await fetch(RPC, { method: "POST", headers: { "content-type": "application/json" }, body })).json();
  if (j.error) throw new Error(j.error.message || "faucet error");
}
async function refreshBalances() {
  for (const role of Object.keys(roles)) {
    const r = roles[role]; const box = $(`${role}-bal`);
    if (!r) { box.textContent = ""; continue; }
    try {
      const bal = await reader.getBalance({ address: r.address });
      const cr = ADDRESS ? await read("credit_of", [r.address]) : "0";
      box.replaceChildren(el("span", null, `Wallet ${gen(bal)} · credited by the desk ${gen(cr)} `));
      if (BigInt(cr) > 0n) { const b = el("button", "secondary", "Withdraw"); b.type = "button"; b.addEventListener("click", () => send(r, "withdraw", [0], 0n, `${LABEL[role]} withdraws ${gen(cr)}`)); box.append(b); }
    } catch {}
  }
}
const acctError = (m) => { $("acct-error").textContent = m; $("acct-error").hidden = !m; };
document.querySelectorAll("[data-temp]").forEach((b) => b.addEventListener("click", () => { acctError(""); tempAccount(b.dataset.temp); }));
document.querySelectorAll("[data-fund]").forEach((b) => b.addEventListener("click", async () => {
  const r = roles[b.dataset.fund]; acctError("");
  if (!r) return acctError(`Create the ${LABEL[b.dataset.fund].toLowerCase()}'s account first.`);
  b.disabled = true;
  try { await faucet(r.address); await new Promise((x) => setTimeout(x, 1500)); await refreshBalances(); } catch (e) { acctError(`Faucet: ${short(e)}`); }
  b.disabled = false;
}));

// ---------------------------------------------------------------- transaction life
const STEPS = [
  ["SENT", "Sent", "Signed in this browser and sent."], ["PENDING", "Queued", "Waiting for a leader."],
  ["PROPOSING", "Leader works", "One validator runs the step: renders the pages, and for a ruling asks its model."],
  ["COMMITTING", "Validators check", "The others run it on their own and vote."], ["REVEALING", "Votes revealed", "Votes are opened and counted."],
  ["ACCEPTED", "Accepted", "A majority agreed; the new state is recorded."], ["FINALIZED", "Finalized", "The appeal window has passed; finality marks arrive now."],
];
const ORDER = STEPS.map((s) => s[0]);
const BAD = { UNDETERMINED: "No majority was reached, so nothing is recorded for now. You may send it again while the window is open: the contract refuses a step that is no longer allowed.", CANCELED: "The transaction was cancelled. Nothing changed.", LEADER_TIMEOUT: "The leader did not answer in time; check the explorer before trying again.", VALIDATORS_TIMEOUT: "The validators did not answer in time; check the explorer before trying again." };
const statusOf = (tx) => String(tx?.statusName ?? tx?.status_name ?? "").toUpperCase();
function drawSteps(cur, failed) {
  const ol = $("steps"); ol.replaceChildren(); const at = ORDER.indexOf(cur);
  STEPS.forEach(([key, title, help], i) => { const li = el("li"); li.className = failed && i >= Math.max(at, 0) ? (i === Math.max(at, 0) ? "failed" : "todo") : i < at ? "done" : i === at ? (key === "FINALIZED" ? "done" : "now") : "todo"; li.append(el("strong", null, title), el("span", null, help)); ol.append(li); });
}
function leaderAnswer(tx) {
  try {
    const lr = tx?.consensus_data?.leader_receipt; const r = (Array.isArray(lr) ? lr[0] : lr)?.result; if (!r) return null; const p = r.payload;
    if (r.status === "rollback") return { reverted: String(typeof p === "string" ? p : (p && p.readable) || "the call was refused") };
    if (p && Array.isArray(p.raw)) { const v = plain(abi.calldata.decode(new Uint8Array(p.raw))); return v && typeof v === "object" ? v : null; }
    return null;
  } catch { return null; }
}
function votesOf(tx) { const v = tx?.consensus_data?.votes || {}; const vals = Object.values(v); const voted = vals.filter((x) => x !== "idle"); return { agree: voted.filter((x) => x === "agree").length, total: voted.length, idle: vals.length - voted.length }; }
function describe(fn, a) {
  if (fn === "open_deal") return `Deal ${a.deal} opened. The buyer may fund until ${a.funding_until} UTC; closing from ${a.closing_from} UTC.`;
  if (fn === "fund") return `The price is in escrow. The deal is LIVE and closes from ${a.closing_from} UTC unless a claim succeeds.`;
  if (fn === "read") return a.kind === "RESULTS" ? `The validators read quarter ${a.quarter}: EBITDA ${fig(a.n1)} against ${fig(a.n0)} (${a.change}); peers ${pct(a.peer_bps)}. Size reached: ${a.size ? "yes" : "no"}; worse than the peers by the size: ${a.excess ? "yes" : "no"}.` : `No reading (${a.reason}). Read again while the window is open.`;
  if (fn === "claim") return a.state === "REFUSED" ? `Refused by code (${a.refusal}): ${a.why}. The bond is credited back.` : `Claim admitted on quarters ${a.quarters.join(" and ")}. The seller may answer until ${a.answer_until} UTC; rule until ${a.rule_until} UTC.`;
  if (fn === "rule" || fn === "rule_appeal") return a.verdict ? `The validators ruled ${a.verdict}. Their agreement means the cause is one of: ${a.basis.join(", ")}.${a.appeal_until ? ` One appeal is possible until ${a.appeal_until} UTC.` : ""}` : `No ruling (${a.reason}): nothing is bound. Rule again while the window is open.`;
  if (fn === "appeal") return `Appeal filed. Rule on it until ${a.rule_until} UTC.`;
  if (fn === "settle_claim") return `Settled: ${a.final}. ${a.moves.map((m) => `${m.what} ${gen(m.wei)} to the ${m.to}`).join("; ")}.${a.terminate_until ? ` The buyer may terminate until ${a.terminate_until} UTC.` : ""}`;
  if (fn === "terminate") return `Terminated (${a.reason}): the price back to the buyer, the shares back to the seller.`;
  if (fn === "close") return `Closed (${a.how}): the price to the seller, the shares to the buyer.`;
  if (fn === "report_missing") return `Quarter ${a.quarter}'s results were never readable in the agreed form: the buyer may terminate until ${a.terminate_until} UTC.`;
  if (fn === "void") return "Void: the buyer never funded; the shares are back with the seller.";
  if (fn === "withdraw") return `${gen(a.amount)} is on its way; it reaches the wallet when the transaction is finalized.`;
  if (fn === "answer") return "The seller's answer is recorded.";
  if (fn === "remark") return `Finality marks posted again: ${(a.posted || []).join(", ")}.`;
  return "Accepted by a majority of validators.";
}
let busy = false;
async function send(who, functionName, args, value, what) {
  if (busy) { $("life").hidden = false; $("life-note").textContent = "A transaction is already running; wait for it to finish."; return null; }
  if (!ADDRESS) { acctError("The try desk is being deployed; come back in a few minutes."); return null; }
  busy = true;
  $("life").hidden = false; $("life-what").textContent = what; $("life-hash").replaceChildren(); $("life-votes").textContent = ""; $("life-note").textContent = "Signing in this browser…"; drawSteps("", false);
  $("life").scrollIntoView({ behavior: "smooth", block: "nearest" });
  let hash, err, fees;
  try { fees = await studioFees(who, functionName, args, value); } catch (e) { drawSteps("SENT", true); $("life-note").textContent = short(e); busy = false; return null; }
  try { hash = await who.client.writeContract({ address: ADDRESS, functionName, args, value: value || 0n, fees }); } catch (e) { err = e; }
  if (err) { drawSteps("SENT", true); $("life-note").textContent = `The network did not confirm the send (${short(err)}). It may or may not have gone out, so this page does not resend it: press Refresh in a minute and look before trying again.`; busy = false; return null; }
  $("life-hash").append(el("span", null, "Transaction "), el("code", null, hash), el("span", null, " · "), link(`${EXPLORER}/tx/${hash}`, "view on the explorer"));
  drawSteps("SENT", false);
  let last = "SENT", fin = null; const start = Date.now();
  while (Date.now() - start < 8 * 60 * 1000) {
    $("life-note").textContent = `Sent ${Math.round((Date.now() - start) / 1000)} s ago. A plain step takes under a minute; a reading or a ruling, where every validator renders the pages, one to three minutes.`;
    await new Promise((r) => setTimeout(r, 3000));
    let tx; try { tx = await reader.getTransaction({ hash }); } catch { continue; }
    const st = statusOf(tx); if (st && st !== last && ORDER.includes(st)) { last = st; drawSteps(st, false); }
    const noMaj = ["NO_MAJORITY", "MAJORITY_DISAGREE", "MAJORITY_TIMEOUT", "DETERMINISTIC_VIOLATION"].includes(String(tx?.resultName ?? tx?.result_name ?? "").toUpperCase());
    if ((st === "ACCEPTED" || st === "FINALIZED") && noMaj) { fin = { ok: false, st: "UNDETERMINED" }; break; }
    if (st === "ACCEPTED" || st === "FINALIZED") { fin = { ok: true, tx }; break; }
    if (BAD[st]) { fin = { ok: false, st }; break; }
  }
  busy = false;
  if (!fin) { $("life-note").textContent = "Not settled after eight minutes. It may still complete; press Refresh later."; return null; }
  if (!fin.ok) { drawSteps(last, true); $("life-note").textContent = BAD[fin.st]; refreshAll(); return null; }
  const a = leaderAnswer(fin.tx);
  const v = votesOf(fin.tx);
  if (v.total) $("life-votes").textContent = `Validator votes: ${v.agree} of the ${v.total} that voted agreed${v.idle ? ` (${v.idle} more not selected this round)` : ""}.`;
  if (a && a.reverted) { drawSteps("REVEALING", true); $("life-note").textContent = `The contract refused this step: ${a.reverted}`; }
  else if (a && a.ok === false) { drawSteps("REVEALING", true); $("life-note").textContent = `The contract refused this step and credited ${gen(a.refunded || "0")} straight back (withdraw it any time): ${a.error}`; }
  else $("life-note").textContent = a ? describe(functionName, a) : "Accepted by a majority of validators.";
  if (functionName === "open_deal" && a && a.deal !== undefined) { const mine = myDeals(); if (!mine.includes(a.deal)) { mine.push(a.deal); store.set("macdesk.deals", JSON.stringify(mine)); } }
  refreshAll();
  return a;
}

// ---------------------------------------------------------------- stories and opening a deal
function storyTerms(slug) {
  const s = STORIES.stories[slug];
  const q0 = Math.ceil(nowS() / 60) * 60 + 6 * 60;
  return {
    deal_name: s.deal, target_name: s.target, buyer_name: "Northgate Pharma AG", target_lei: s.lei, buyer: roles.b.address,
    price_wei: PRICE.toString(), shares: 1000000, quarters: [0, 1].map((k) => ({ period_end: STORIES.periods[k], publish_at: fmtUTC(q0 + k * 60) })),
    results_url_template: s.results_url_template, peer_url_template: s.peer_url_template, peer_index_name: STORIES.peer, peer_index_code: STORIES.code,
    regulator_url: s.regulator_url, metric: "EBITDA", currency_label: "EUR m", number_format: { decimal_separator: ".", thousands_separator: ",", decimals: 1 },
    size_bps: 4000, quarters_required: 2, unexplained_cause: s.unexplained, carve_outs: CARVE, windows: WIN, claim_bond_wei: BOND.toString(), appeal_bond_wei: ABOND.toString(),
  };
}
const urlOf = (tpl, k) => tpl.replace("{k}", String(k)).replace("{date}", STORIES.periods[k]);
function drawStory() {
  const slug = $("story").value; const s = STORIES.stories[slug];
  $("story-text").textContent = `${s.target}. What happens if you follow it through: ${s.plan}.`;
  const box = $("story-links"); box.replaceChildren(el("span", null, "Its pages: "));
  [0, 1].forEach((k) => { box.append(link(urlOf(s.results_url_template, k), `results, quarter ${k}`), el("span", null, " · "), link(urlOf(s.peer_url_template, k), `peers, quarter ${k}`), el("span", null, " · ")); });
  box.append(link(s.regulator_url, "regulator's register"));
}
for (const slug of TRY) { const o = el("option", null, `${STORIES.stories[slug].title} (${STORIES.stories[slug].target})`); o.value = slug; $("story").append(o); }
$("story").addEventListener("change", drawStory);
drawStory();
$("btn-open").addEventListener("click", () => {
  acctError("");
  if (!roles.s || !roles.b) return acctError("Create both accounts first, and get test GEN for each.");
  const slug = $("story").value;
  send(roles.s, "open_deal", [JSON.stringify(storyTerms(slug))], 0n, `The seller opens "${STORIES.stories[slug].deal}" (${STORIES.stories[slug].target})`);
});

// ---------------------------------------------------------------- the deal panel
const myDeals = () => { try { return JSON.parse(store.get("macdesk.deals") || "[]"); } catch { return []; } };
function btn(label, cls, fn) { const b = el("button", cls, label); b.type = "button"; b.addEventListener("click", fn); return b; }
const isMine = (d, role) => roles[role] && roles[role].address.toLowerCase() === d[role === "s" ? "seller" : "buyer"];
function verdictPill(v) { return el("span", `pill ${v === "MAE" ? "mae" : v === "NOT_MAE" ? "ok" : "gold"}`, v); }

function drawDeal(d, terms) {
  const box = el("div", "deal"); const now = nowS(); const slug = Object.keys(STORIES.stories).find((k) => STORIES.stories[k].lei === terms.target_lei && STORIES.stories[k].deal === terms.deal_name);
  const h = el("h4", null, `Deal ${d.id} · ${terms.deal_name} · ${terms.target_name}`); h.append(el("span", "pill", d.state)); box.append(h);
  const sched = d.schedule.map((q) => `quarter ${q.k} (ended ${q.period_end}) published ${q.publish_at.slice(11)}, read until ${q.read_until.slice(11)}, claim until ${q.claim_until.slice(11)}`).join(" · ");
  box.append(el("p", "small", `Price ${gen(terms.price_wei)} · ${terms.shares.toLocaleString()} shares · funding until ${hhmm(d.funding_until)} · ${sched} · closing from ${d.closing_from.slice(11)} UTC · shares now with: ${d.share_record === "ESCROW" ? "the escrow" : d.share_record === d.buyer ? "the buyer" : "the seller"}`));
  // readings
  const tbl = el("table"); const tr0 = el("tr"); ["Quarter", "EBITDA (EUR m)", "Change", "Peers", "Size (40%)", "Worse than peers by 40 pts", "Final"].forEach((x) => tr0.append(el("th", null, x))); tbl.append(tr0);
  for (const q of d.schedule) {
    const r = d.readings[String(q.k)]; const tr = el("tr");
    if (r && r.kind === "RESULTS") [q.k, `${fig(r.n1)} vs ${fig(r.n0)}`, pct(r.change_bps), pct(r.pm), r.size ? "yes" : "no", r.excess ? "yes" : "no", r.marked ? "yes" : "waiting"].forEach((x) => tr.append(el("td", x === "yes" ? "yes" : x === "no" ? "no" : null, x)));
    else [q.k, r ? `no reading (${r.reason})` : "not read", "", "", "", "", ""].forEach((x) => tr.append(el("td", null, x)));
    tbl.append(tr);
  }
  box.append(tbl);
  const acts = el("div", "actions"); const B = roles.b, S = roles.s; const anyone = B || S;
  const doit = (label, cls, who, fn, args, value, what) => acts.append(btn(label, cls, () => { if (!who) return acctError("Create the accounts first."); send(who, fn, args, value || 0n, what); }));
  const open = d.claims.find((c) => ["OPEN", "RULED", "APPEALED"].includes(c.state));
  if (d.state === "FUNDING") {
    if (now < d.funding_until) doit("Fund the price (buyer)", "go", B, "fund", [d.id], PRICE, `The buyer funds deal ${d.id}`);
    else doit("Void (never funded)", "secondary", anyone, "void", [d.id], 0n, `Void deal ${d.id}`);
  }
  if (d.state === "LIVE") {
    for (const q of d.schedule) {
      const r = d.readings[String(q.k)]; const pub = parseUTC(q.publish_at), ru = parseUTC(q.read_until), cu = parseUTC(q.claim_until);
      if ((!r || r.kind !== "RESULTS") && now >= pub && now < ru) doit(`Read quarter ${q.k}`, "", anyone, "read", [d.id, q.k], 0n, `Read quarter ${q.k}: the validators render the results page and the peer page`);
      if ((!r || r.kind !== "RESULTS") && now < pub) acts.append(el("span", "small", `Quarter ${q.k} is published ${rel(pub)}. `));
      const running = d.term_until && now < d.term_until;
      if ((!r || r.kind !== "RESULTS") && now >= ru && now < parseUTC(d.report_until[q.k]) && !running && !d.waived && !open && !(d.missing || []).includes(q.k) && !(r && r.target_seen)) doit(`Report quarter ${q.k} missing`, "warn", anyone, "report_missing", [d.id, q.k], 0n, `Report quarter ${q.k}'s results missing`);
      if (r && r.kind === "RESULTS" && q.k >= 1 && now < cu && !open && !running && !d.waived && !d.claims.some((c) => c.k >= q.k && c.state !== "REFUSED")) {
        if (r.marked && d.readings[String(q.k - 1)] && d.readings[String(q.k - 1)].marked) doit(`Claim an MAE ending with quarter ${q.k} (buyer, bond 0.2)`, "warn", B, "claim", [d.id, q.k, CLAIM_TEXT], BOND, `The buyer claims an MAE on quarters ${q.k - 1} and ${q.k}`);
        else acts.append(el("span", "small", "Waiting for the readings to be finalized before a claim. "));
      }
    }
    if (open) {
      const c = open;
      if (c.state === "OPEN") {
        if (now < c.response_until && !c.answered_at) doit("Answer (seller)", "secondary", S, "answer", [d.id, ANSWER_TEXT], 0n, "The seller answers the claim");
        if ((c.answered_at || now >= c.response_until) && now < c.ruling_until) doit("Ask the validators to rule", "go", anyone, "rule", [d.id], 0n, "The validators rule on the claim");
        if (now < c.response_until && !c.answered_at) acts.append(el("span", "small", `Ruling opens when the seller answers or ${rel(c.response_until)}. `));
        if (now >= c.ruling_until) doit("Settle (no ruling in time)", "secondary", anyone, "settle_claim", [d.id], 0n, "Settle the claim with no ruling");
      }
      if (c.state === "RULED") {
        const loser = c.ruling.verdict === "MAE" ? S : B;
        if (now < c.appeal_until) doit(`Appeal (${c.ruling.verdict === "MAE" ? "seller" : "buyer"}, bond 0.3)`, "secondary", loser, "appeal", [d.id, "Please look at the evidence again."], ABOND, "The side that lost appeals");
        if (now < c.appeal_until) acts.append(el("span", "small", `Appeal window ends ${rel(c.appeal_until)}. `));
        else if (c.ruling.marked) doit("Settle the claim", "go", anyone, "settle_claim", [d.id], 0n, "Settle the claim");
        else { acts.append(el("span", "small", "Waiting for the ruling to be finalized. ")); if (now - c.ruling.at > 240) doit("Re-post the finality mark", "secondary", anyone, "remark", [d.id], 0n, "Re-post lost finality marks"); }
      }
      if (c.state === "APPEALED") {
        const a = c.appeal;
        if (!a.at && now < a.until) doit("Ask the validators to rule on the appeal", "go", anyone, "rule_appeal", [d.id], 0n, "The validators rule on the appeal");
        if ((a.at && a.marked) || (!a.at && now >= a.until && c.ruling.marked)) doit("Settle the claim", "go", anyone, "settle_claim", [d.id], 0n, "Settle the claim");
        else if (a.at) acts.append(el("span", "small", "Waiting for the appeal ruling to be finalized. "));
      }
    }
    if (d.term_until && now < d.term_until) { doit(`Terminate (buyer) · ${d.term_reason}`, "warn", B, "terminate", [d.id], 0n, "The buyer terminates"); acts.append(el("span", "small", `Termination right until ${rel(d.term_until)}; letting it pass is a waiver and the deal can close at once. `)); }
    const running = d.term_until && now < d.term_until;
    const unreadOpen = d.schedule.some((q) => { const r = d.readings[String(q.k)]; return (!r || r.kind !== "RESULTS") && !(d.missing || []).includes(q.k) && now < parseUTC(d.report_until[q.k]); });
    if (!open && !running && (d.waived || (now >= parseUTC(d.closing_from) && !unreadOpen))) doit("Close the deal", "go", anyone, "close", [d.id], 0n, "Close: price to the seller, shares to the buyer");
    else if (!open && !running) acts.append(el("span", "small", `The deal closes from ${d.closing_from.slice(11)} UTC (${rel(parseUTC(d.closing_from))}). `));
  }
  if (["CLOSED", "TERMINATED", "VOID"].includes(d.state)) acts.append(el("span", "small", `Ended ${hhmm(d.ended_at)}: ${d.ended_how}. Withdraw what was credited from the accounts card.`));
  box.append(acts);
  for (const c of d.claims) {
    const cb = el("div", "claimbox"); const head = el("div"); head.append(el("b", null, `Claim ${c.j} on quarters ${(c.quarters || []).join(" and ") || c.k} · ${c.state}`));
    if (c.state === "REFUSED") head.append(el("span", null, ` · ${c.refusal}: ${c.why}`));
    if (c.ruling) { head.append(el("span", null, " · first ruling ")); head.append(verdictPill(c.ruling.verdict)); }
    if (c.appeal && c.appeal.verdict) { head.append(el("span", null, ` · appeal by the ${c.appeal.by_role} `)); head.append(verdictPill(c.appeal.verdict)); }
    if (c.final) { head.append(el("span", null, " · final ")); head.append(verdictPill(c.final)); }
    cb.append(head);
    if (c.statement) cb.append(el("div", "small", `Buyer: "${c.statement}"`));
    if (c.answer) cb.append(el("div", "small", `Seller: "${c.answer}"`));
    if (c.basis && c.basis.length) cb.append(el("div", "small", `What the validators' agreement establishes: the cause is one of ${c.basis.join(", ")}.`));
    if (c.moves) cb.append(el("div", "small", `Bonds: ${c.moves.map((m) => `${m.what} ${gen(m.wei)} to the ${m.to}`).join("; ")}.`));
    if (c.attempts && c.attempts.some((x) => x.kind === "NONE")) cb.append(el("div", "small", `Rulings with no answer: ${c.attempts.filter((x) => x.kind === "NONE").map((x) => x.reason).join(", ")}.`));
    box.append(cb);
  }
  if (slug) { const s = STORIES.stories[slug]; const p = el("p", "small"); p.append(el("span", null, "Pages: "), link(urlOf(s.results_url_template, 0), "results 0"), el("span", null, " · "), link(urlOf(s.results_url_template, 1), "results 1"), el("span", null, " · "), link(s.regulator_url, "register")); box.append(p); }
  return box;
}

let gen0 = 0;
async function loadDeals() {
  const box = $("deals"); const ids = myDeals(); const g = ++gen0;
  if (!ADDRESS) { box.replaceChildren(el("p", "small", "The try desk is being deployed; this page will point to it shortly.")); return; }
  if (!ids.length) { box.replaceChildren(el("p", "small", "Open a deal to see it here.")); return; }
  const frag = document.createDocumentFragment();
  for (const i of ids.slice().reverse().slice(0, 4)) {
    try { const [d, t] = await Promise.all([read("get_deal", [i]), read("get_terms", [i])]); frag.append(drawDeal(d, t)); } catch (e) { frag.append(el("p", "small", `Deal ${i}: ${short(e)}`)); }
  }
  if (g === gen0) box.replaceChildren(frag);
}
async function refreshAll() { await loadDeals(); refreshBalances(); }
$("btn-refresh").addEventListener("click", refreshAll);

// ---------------------------------------------------------------- the recorded runs
async function loadRuns() {
  const box = $("runs-box");
  try {
    const idx = await (await fetch("./runs/index.json", { cache: "no-store" })).json();
    const frag = document.createDocumentFragment();
    for (const run of idx.runs) {
      const chk = await (await fetch(`./runs/${run.check}`, { cache: "no-store" })).json();
      const p = el("p"); p.append(el("b", null, `${run.title}. `), el("span", null, `${chk.transactions} transactions, every one matching the chain: ${chk.transactions_match ? "yes" : "no"}. Validator votes on readings and rulings: ${chk.consensus_votes.for} for, ${chk.consensus_votes.against} against. Deployed code identical to contracts/mac_desk.py${run.code ? ` (${run.code})` : ""}: ${Object.values(chk.desks).every((x) => x.code_matches) ? "yes" : "no"}. Balances reconcile: ${Object.values(chk.desks).every((x) => x.balance_reconciles) ? "yes" : "no"}. All checks: ${chk.all_match ? "passed" : "see the record"}.`));
      frag.append(p);
      const grid = el("div", "runs-grid");
      for (const [slug, e] of Object.entries(chk.deals)) {
        const s = STORIES.stories[slug]; const card = el("div", "run"); const h = el("h4", null, `${s.title}`); h.append(el("span", "pill", e.state)); card.append(h);
        card.append(el("div", "small", s.target));
        const cl = (e.claims || []).map((c) => c.state === "REFUSED" ? `claim on quarter ${c.k} refused (${c.refusal})` : `claim on quarter ${c.k}: first ${c.first || "-"}${c.appeal ? `, appeal ${c.appeal}` : ""}, final ${c.final}`).join("; ");
        card.append(el("p", "small", cl || (slug === "s0" ? "never funded: void" : slug === "s7" ? "results never readable: missing, terminated" : "")));
        card.append(el("p", "small", `Expected: ${e.expected_state}${e.expected_final ? ", " + e.expected_final : ""} · as expected: ${e.all_ok ? "yes" : "no"}`));
        if (run.notes && run.notes[slug]) card.append(el("p", "small", run.notes[slug]));
        const desk = Object.entries(chk.desks).find(([, x]) => x && run.desks && run.desks[slug] === x.address);
        grid.append(card);
      }
      frag.append(grid);
      const links = el("p", "small"); links.append(el("span", null, "Desks: "));
      Object.entries(chk.desks).forEach(([n, x]) => { links.append(link(`${EXPLORER}/address/${x.address}`, `${n} ${x.address.slice(0, 8)}…`), el("span", null, " ")); });
      links.append(el("span", null, "· "), link(`${REPO}/blob/main/examples/${run.record}`, "record"), el("span", null, " · "), link(`${REPO}/blob/main/examples/${run.check}`, "check"));
      frag.append(links);
    }
    box.replaceChildren(frag);
  } catch { box.replaceChildren(el("p", "small", "The recorded run will be published here once it has finished and been checked against the chain.")); }
}

if (ADDRESS) $("desk-line").replaceChildren(el("span", null, "Try desk: "), link(`${EXPLORER}/address/${ADDRESS}`, ADDRESS));
for (const role of Object.keys(roles)) if (store.get(`macdesk.temp.${role}`)) tempAccount(role);
refreshAll();
loadRuns();
setInterval(() => { if (!busy) refreshAll(); }, 30000);
