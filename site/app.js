"use strict";
/* 화면은 data/ 의 파일만 읽는다. 값은 모두 textContent 로 넣는다. */
const ROUNDS = 5;
const $ = (id) => document.getElementById(id);
const files = new Map();
let index = null, game = null;

function el(tag, cls, text, more = {}) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return Object.assign(e, more);
}
async function read(path) {
  const r = await fetch("data/" + path);
  if (!r.ok) throw new Error("자료를 읽지 못했습니다 (" + r.status + ")");
  return r.json();
}
function category(key) {
  if (!files.has(key)) files.set(key, read("c/" + encodeURIComponent(key) + ".json").catch((e) => { files.delete(key); throw e; }));
  return files.get(key);
}
const sum = (xs) => xs.reduce((a, b) => a + b, 0);
const any = (xs) => xs[Math.floor(Math.random() * xs.length)];
const day = (s) => Number(s.slice(5, 7)) + "월 " + Number(s.slice(8, 10)) + "일";

/* 두 브랜드 견주기. 답은 서로 얽혀 있어(같은 질문 · 같은 AI) 작은 차이는 '비슷함' 으로 본다: 차이가 두 횟수 합의 제곱근의 1.5배를 넘어야 뚜렷 */
function duel(d, i, j) {
  const a = d.brands[i], b = d.brands[j];
  const per = d.ais.map((ai, k) => ({ name: ai.name, trials: d.trials[k], a: a.mentions[k], b: b.mentions[k] }));
  const A = sum(a.mentions), B = sum(b.mentions);
  return { a, b, per, A, B, trials: sum(d.trials), winsA: per.filter((x) => x.a > x.b).length, winsB: per.filter((x) => x.b > x.a).length,
    clear: Math.abs(A - B) > 1.5 * Math.sqrt(A + B), gap: per.reduce((m, x) => Math.abs(x.a - x.b) > Math.abs(m.a - m.b) ? x : m),
    both: d.pairs[Math.min(i, j) + "-" + Math.max(i, j)] || 0 };
}
function headline(x) {
  if (!x.clear) return "AI들은 둘을 비슷하게 자주 말했어요";
  const same = x.per.length - x.winsA - x.winsB, n = x.per.length;
  const [w, l, name] = x.winsA >= x.winsB ? [x.winsA, x.winsB, x.a.name] : [x.winsB, x.winsA, x.b.name];
  if (w === l) return `AI ${n}곳이 ${w} 대 ${l}로 갈렸어요`;
  return `AI ${n}곳 중 ${w}곳이 ‘${name}’ 쪽` + (same ? ` (같음 ${same}곳)` : "");
}

/* 가운데에서 양쪽으로 뻗는 막대. 모든 줄이 같은 자를 쓴다 */
function fly(rows, unit) {
  const scale = Math.max(...rows.flatMap((r) => [r.a / r.of, r.b / r.of])) || 1;
  const ul = el("ul", "fly");
  for (const r of rows) {
    const li = el("li");
    li.append(el("span", "name", r.name));
    for (const side of ["a", "b"]) {
      const h = el("span", "half " + side), bar = el("span", "bar");
      bar.style.width = `calc((100% - 96px) * ${(r[side] / r.of / scale).toFixed(4)})`;   // 96px 는 숫자 자리. 숫자 길이가 막대 길이를 바꾸면 안 된다
      h.append(bar, el("b", "", unit(r[side], r.of)));
      li.append(h);
    }
    ul.append(li);
  }
  return ul;
}
function legend(x) {
  const k = el("div", "key");
  const a = el("span", "a"), b = el("span", "b");
  a.append(document.createTextNode(x.a.name), el("i"));
  b.append(el("i"), document.createTextNode(x.b.name));
  k.append(a, b);
  return k;
}
const perAi = (x) => fly(x.per.map((p) => ({ name: p.name, a: p.a, b: p.b, of: p.trials })), (n, of) => `${Math.round(n / of * 100)}% (${n}번)`);

function ranks(d, i) {
  const r = d.ranks[i];
  if (!r) return "";
  return d.weeks.map((w, k) => r[k] ? `${day(w)} ${r[k]}위` : "").filter(Boolean).join(" → ");
}
function result(d, i, j) {
  const x = duel(d, i, j), box = el("div", "card");
  box.append(el("h2", "", headline(x)));
  box.append(el("p", "soft", `모두 더하면 ${x.trials}번 물어 ‘${x.a.name}’ ${x.A}번, ‘${x.b.name}’ ${x.B}번. ` + (x.clear ? "차이가 뚜렷합니다." : "우연으로도 나올 만한 작은 차이입니다.")));
  box.append(legend(x), perAi(x));
  box.append(...why(d, i, j, x, 6), numbers(x), share(d, x));
  return box;
}
/* 순위 흐름 · 함께 나온 횟수 · 참고 사이트. 퀴즈의 답과 자세히 보기가 함께 쓴다 */
function why(d, i, j, x, most) {
  const facts = el("ul", "facts"), out = [];
  if (x.gap.a !== x.gap.b) facts.append(el("li", "", `가장 크게 갈린 AI: ${x.gap.name} (‘${x.a.name}’ ${x.gap.a}번, ‘${x.b.name}’ ${x.gap.b}번)`));
  facts.append(el("li", "", x.both ? `한 답에 둘이 함께 나온 적: ${x.both}번` : "한 답에 둘이 함께 나온 적은 자료에 없습니다"));
  for (const [b, n] of [[x.a, i], [x.b, j]]) if (ranks(d, n)) facts.append(el("li", "", `‘${b.name}’ 순위: ${ranks(d, n)}`));
  out.push(el("h3", "", "눈여겨볼 것"), facts);
  const sites = d.sites.map((s) => ({ name: s.domain, a: s.by[i] || 0, b: s.by[j] || 0, of: 1 })).filter((s) => s.a + s.b > 0).sort((p, q) => q.a + q.b - p.a - p.b).slice(0, most);
  if (sites.length) {
    out.push(el("h3", "", "이 브랜드를 말한 답이 참고한 사이트"), legend(x), fly(sites, (n) => n + "번"));
  }
  out.push(el("p", "soft", "함께 나온 횟수와 참고한 사이트는 순위에 넣지 않는 AI의 답까지 센 수라, 위 횟수보다 클 수 있습니다."));
  return out;
}
/* 1372 소비자상담에서 이 품목을 가장 많이 상담한 까닭. 브랜드 이야기가 아니라서 대결 카드와 따로 둔다. 자료가 없거나 읽지 못하면 이 칸만 빠진다 */
let consult = null;
const advice = async (key) => (await (consult ||= read("consult.json").catch(() => ({ categories: {} })))).categories[key];
function adviceCard(c) {
  const box = el("div", "card"), list = el("ol", "check");
  box.append(el("h2", "", `‘${c.name}’ 고르기 전에 확인할 것`), el("p", "soft", `전국 소비자상담 ${c.n.toLocaleString("ko")}건에서 가장 많이 상담한 까닭입니다. 회사 이름은 자료에 없어, 위 두 브랜드에 대한 상담이 아닙니다.` + (c.few ? " 상담이 적어 참고만 하세요." : "")));
  for (const t of c.top) {
    const li = el("li"), bar = el("span", "part");
    bar.append(el("i"));
    bar.firstChild.style.width = t.pct + "%";
    li.append(el("b", "", `${t.why} ${t.pct}%`), el("span", "soft", ` ${t.n.toLocaleString("ko")}건 · 모든 품목은 ${t.all}%`), bar, el("span", "do", t.check));
    list.append(li);
  }
  box.append(list, el("p", "soft", `센 품목: ${c.items.join(", ")}. 자료: 공정거래위원회 1372 소비자상담 (공공데이터포털). 확인할 것은 이 화면이 쓴 말입니다.`));
  return box;
}
function numbers(x) {
  const t = el("table"), head = el("tr"), det = el("details");
  for (const h of ["AI", "물은 횟수", x.a.name, x.b.name]) head.append(el("th", "", h, { scope: "col" }));
  t.append(head);
  for (const p of x.per) {
    const tr = el("tr");
    tr.append(el("td", "", p.name), el("td", "", p.trials), el("td", "", p.a), el("td", "", p.b));
    t.append(tr);
  }
  det.append(el("summary", "", "숫자로 보기"), t);
  return det;
}
function share(d, x) {
  const row = el("div", "row"), b = el("button", "main", "이 대결 링크 복사", { type: "button" });
  b.onclick = () => copy(b, location.href.split("#")[0] + address(d.key, x.a.slug, x.b.slug));
  row.append(b, el("a", "", `GenRank.com에서 ‘${d.name}’ 순위 보기`, { href: "https://www.genrank.com/ko-kr/c/" + d.key, target: "_blank", rel: "noopener" }));
  return row;
}
async function copy(button, text) {
  const was = button.textContent;
  try { await navigator.clipboard.writeText(text); button.textContent = "복사했어요"; } catch { button.textContent = "복사하지 못했어요"; }
  setTimeout(() => { button.textContent = was; }, 1800);
}

/* 직접 골라 보기 */
const address = (k, a, b) => "#" + ["duel", k, a, b].map(encodeURIComponent).join("/");
function options(select, rows, value) {
  select.replaceChildren(...rows.map(([v, t]) => el("option", "", t, { value: v })));
  select.value = value;
}
async function showDuel(key, a, b) {
  const d = await category(key), at = (s, not) => { const i = d.brands.findIndex((x) => x.slug === s); return i >= 0 && i !== not ? i : d.brands.findIndex((_, n) => n !== not); };
  const i = at(a, -1), j = at(b, i);
  options($("pick-cat"), index.categories.map((c) => [c.key, c.name]), key);
  const rows = d.brands.map((x) => [x.slug, `${x.name} (${x.rank}위)`]);
  options($("pick-a"), rows.filter((_, n) => n !== j), d.brands[i].slug);
  options($("pick-b"), rows.filter((_, n) => n !== i), d.brands[j].slug);
  const c = await advice(key);
  $("result").replaceChildren(result(d, i, j), ...(c ? [adviceCard(c)] : []));
}
async function randomDuel() {
  const d = await category(any(index.categories).key), i = Math.floor(Math.random() * d.brands.length);
  const j = (i + 1 + Math.floor(Math.random() * (d.brands.length - 1))) % d.brands.length;
  location.hash = address(d.key, d.brands[i].slug, d.brands[j].slug);
}

/* 맞혀 보기 — 차이가 뚜렷한 대결만 낸다. 한쪽 이름이 다른 쪽에 들어 있으면(하기스 · 하기스 네이처메이드) 같은 브랜드라 내지 않는다 */
const plain = (s) => s.toLowerCase().replace(/[^0-9a-z가-힣]/g, "");
const akin = (a, b) => plain(a).includes(plain(b)) || plain(b).includes(plain(a));
function fair(d) {
  const pairs = [];
  for (let i = 0; i < d.brands.length; i++) for (let j = 0; j < d.brands.length; j++)
    if (i !== j && duel(d, i, j).clear && !akin(d.brands[i].name, d.brands[j].name)) pairs.push([i, j]);
  return pairs;
}
async function newGame() {
  const keys = index.categories.map((c) => c.key), rounds = [];
  while (keys.length && rounds.length < ROUNDS) {
    const d = await category(keys.splice(Math.floor(Math.random() * keys.length), 1)[0]), pairs = fair(d);
    if (pairs.length) rounds.push([d, ...any(pairs)]);
  }
  game = { rounds, at: 0, marks: [] };
}
function dots() {
  const box = el("div", "dots");
  for (let n = 0; n < game.rounds.length; n++) box.append(el("i", game.marks[n] === undefined ? "" : game.marks[n] ? "ok" : "no"));
  box.setAttribute("role", "img");
  box.setAttribute("aria-label", `${game.rounds.length}문제 중 ${game.marks.length}문제 풀었고 ${game.marks.filter(Boolean).length}개 맞힘`);
  return box;
}
function renderQuiz() {
  const card = el("div", "card");
  card.append(dots());
  if (game.at >= game.rounds.length) return finish(card);
  const [d, i, j] = game.rounds[game.at], x = duel(d, i, j), answer = x.A > x.B ? "a" : "b";
  card.append(el("p", "soft", `${game.at + 1}번째 문제 · ${d.name}`), el("h2", "", "AI들이 더 자주 말한 쪽은 어디일까요?"));
  const vs = el("div", "vs"), after = el("div", "", undefined, { ariaLive: "polite" });
  const buttons = ["a", "b"].map((s) => el("button", s, x[s].name, { type: "button" }));
  buttons.forEach((b, n) => {
    b.onclick = () => {
      const ok = (n ? "b" : "a") === answer;
      game.marks.push(ok);
      buttons.forEach((o, m) => { o.disabled = true; if ((m ? "b" : "a") !== answer) o.classList.add("lose"); });
      card.firstChild.replaceWith(dots());
      const next = el("button", "main", game.at + 1 < game.rounds.length ? "다음 문제" : "결과 보기", { type: "button" });
      next.onclick = () => { game.at++; renderQuiz(); };
      const more = el("a", "", "이 대결 자세히 보기", { href: address(d.key, x.a.slug, x.b.slug) }), row = el("div", "row");
      row.append(next, more);
      after.append(el("p", "say", ok ? "맞았어요!" : "아쉬워요."), el("p", "soft", `${x.trials}번 물어 ‘${x.a.name}’ ${x.A}번, ‘${x.b.name}’ ${x.B}번 나왔어요.`), legend(x), perAi(x), row, ...why(d, i, j, x, 3));
      advice(d.key).then((c) => { if (c) after.append(el("h3", "", `‘${d.name}’ 고르기 전에`), el("p", "", c.top[0].check), el("p", "soft", `이 품목 소비자상담에서 가장 많은 까닭은 ‘${c.top[0].why}’(${c.top[0].pct}%)입니다. 두 브랜드에 대한 상담은 아닙니다. 자료: 공정거래위원회 1372 소비자상담`)); });
      next.focus({ preventScroll: true });
    };
  });
  vs.append(...buttons);
  card.append(vs, after);
  $("quiz").replaceChildren(card);
}
function finish(card) {
  const ok = game.marks.filter(Boolean).length, n = game.rounds.length;
  const word = ok === n ? "AI 마음을 다 읽었네요" : ok >= n / 2 ? "AI 눈치가 꽤 빠르네요" : "AI 생각은 우리와 많이 다르네요";
  card.append(el("h2", "", `${n}문제 중 ${ok}개 맞혔어요`), el("p", "", word));
  const row = el("div", "row"), again = el("button", "main", "새 문제 풀기", { type: "button" }), tell = el("button", "", "결과 복사", { type: "button" });
  again.onclick = () => start(newGame);
  tell.onclick = () => copy(tell, `AI 픽 대결: ${n}문제 중 ${ok}개 맞혔어요. ${game.marks.map((m) => m ? "🟦" : "⬜").join("")} ${location.href.split("#")[0]}`);
  row.append(again, tell);
  card.append(row);
  $("quiz").replaceChildren(card);
}
async function start(first) {
  try { await first(); renderQuiz(); } catch (e) { fail(e); }
}

function fail(e) {
  $("problem").textContent = (e && e.message || "문제가 생겼습니다") + ". 새로고침해 주세요.";
  $("problem").hidden = false;
}
async function route() {
  $("problem").hidden = true;
  let p;
  try { p = location.hash.slice(1).split("/").map(decodeURIComponent); } catch { p = []; }
  const isDuel = p[0] === "duel";
  $("quiz").hidden = isDuel; $("duel").hidden = !isDuel; $("board").hidden = isDuel; $("consult").hidden = isDuel;
  $("tab-quiz").setAttribute("aria-pressed", String(!isDuel));
  $("tab-duel").setAttribute("aria-pressed", String(isDuel));
  try {
    if (isDuel) await showDuel(index.categories.some((c) => c.key === p[1]) ? p[1] : index.categories[0].key, p[2], p[3]);
    else if (!game) await start(newGame);
  } catch (e) { fail(e); }
}
async function begin() {
  try { index = await read("index.json"); } catch (e) { return fail(e); }
  $("source").textContent = `자료: GenRank.com · ${index.window[0]} 주부터 ${index.window[1]} 주까지, 한국어 질문에 대한 AI 답변`;
  $("tab-quiz").onclick = () => { location.hash = "#quiz"; };
  $("tab-duel").onclick = () => { location.hash = "#duel"; };
  $("shuffle").onclick = () => randomDuel().catch(fail);
  const go = () => { location.hash = address($("pick-cat").value, $("pick-a").value, $("pick-b").value); };
  $("pick-cat").onchange = () => { location.hash = address($("pick-cat").value, "", ""); };
  $("pick-a").onchange = $("pick-b").onchange = go;
  addEventListener("hashchange", route);
  route();
}
begin();
