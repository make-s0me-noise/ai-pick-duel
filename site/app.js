"use strict";
/* 화면은 data/ 의 파일만 읽는다. 값은 모두 textContent 로 넣는다. */
const FIRST = "services-fitness-gyms";                  // 처음 보여 줄 분야
const $ = (id) => document.getElementById(id);
const files = new Map();
let index = null;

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
/* 순위 흐름 · 함께 나온 횟수 · 참고 사이트 (둘이 견주기의 자세히 보기) */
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
/* 분야로 보기 (첫 화면, 12-29 사장: 한 화면으로 잇고 맞혀 보기는 뺀다): 1 AI마다 가장 자주 말한 이름 → 2 그 답이 참고한 곳 → 3~5 여러 AI가 말한 이름 + 많이 상담한 까닭으로 붙여 넣을 질문.
   GenRank 자료와 상담 자료는 서로 묶지 않는다(상담 자료에는 회사 이름이 없다) */
const MOST = 4, FEWEST = 2, AIS = 5, USUAL = 6, SCATTERED = 1 / 6;     // USUAL: 한국 순위가 세는 AI 수 (fetch_data.py 의 USUAL_AIS)
const total = (b) => sum(b.mentions), spoke = (b) => b.mentions.filter((n) => n > 0).length;
let consult = null, wish = "";
/* 자료가 없거나 읽지 못하면 '확인할 것' 만 빠진다 */
const advice = async (key) => {
  const all = await (consult ||= read("consult.json").catch(() => ({ months: [], categories: {} })));
  return all.categories[key] ? { ...all.categories[key], months: all.months } : null;
};
const span = (m) => `${m[0].slice(0, 4)}년 ${Number(m[0].slice(4))}월부터 ${m.at(-1).slice(0, 4) === m[0].slice(0, 4) ? "" : m.at(-1).slice(0, 4) + "년 "}${Number(m.at(-1).slice(4))}월까지`;
/* 처음에 넣어 주는 이름: AI 여섯 곳 중 다섯 곳 이상이 한 번이라도 말한 것을 많이 나온 순서로. 이름이 겹치는 것(하기스 · 하기스 네이처메이드)은 하나만 */
function common(d) {
  const out = [];
  for (const b of [...d.brands].sort((p, q) => total(q) - total(p)))
    if (out.length < MOST && spoke(b) >= AIS && !out.some((o) => akin(o.name, b.name))) out.push(b);
  return out;
}
const scattered = (d) => Math.max(...d.brands.map(total)) / sum(d.trials) < SCATTERED;
/* 처음에 넣어 줄 이름이 둘이 안 될 때의 까닭 (12-26 사장: 화면은 멈추지 않고 까닭을 알린 뒤 직접 고르게 한다) */
function shortage(d, k) {
  const n = d.ais.length, have = k ? `${k}개뿐입니다` : "없습니다";
  if (n < AIS) return `이번 자료는 AI ${n}곳만 집계돼, ${AIS}곳 이상이 함께 말한 이름을 고를 수 없습니다.`;
  if (n === AIS) return `이번 자료는 AI ${n}곳만 집계돼, ${AIS}곳이 모두 말한 이름이 ${have}.`;
  return `AI ${n}곳의 답이 갈려, ${AIS}곳 이상이 함께 말한 이름이 ${have}.`;
}
function sources(d, picks) {
  const at = picks.map((b) => d.brands.indexOf(b));
  return d.sites.map((s) => [s.domain, sum(at.map((i) => s.by[i] || 0))]).filter((s) => s[1] > 0).sort((p, q) => q[1] - p[1]).slice(0, 3).map((s) => s[0]);
}
function question(d, picks, c, mine) {
  const n = d.ais.length, sites = sources(d, picks), out = [`‘${d.name}’에서 하나를 고르려고 합니다. 다음을 비교해 주세요: ${picks.map((b) => b.name).join(", ")}`];
  if (mine) out.push(`내 조건: ${mine}`);
  const from = `(GenRank.com, ${d.window[0]} 주부터 ${d.window[1]} 주까지)`;
  // AI 다섯 곳이 안 되게 나온 이름은 직접 넣은 것이다 — 여러 AI 가 고루 말한 이름처럼 읽히지 않게 따로 적는다
  out.push("", picks.some((b) => spoke(b) < AIS)
    ? `이 이름들은 제가 직접 골랐습니다. AI ${n}곳에 한국어로 모두 ${sum(d.trials)}번 물었을 때 나온 횟수는 아래와 같습니다 ${from}. 좋다는 평가가 아닙니다.`
    : `이 이름들은 AI ${n}곳에 한국어로 모두 ${sum(d.trials)}번 물었을 때 나온 횟수를 보고 골랐습니다 ${from}. 좋다는 평가가 아닙니다.`);
  for (const b of picks) out.push(`- ${b.name}: ${total(b)}번, AI ${n}곳 중 ${spoke(b)}곳`);
  if (c) {
    out.push("", `브랜드마다 꼭 확인해 주세요. 이 품목의 소비자상담에서 많았던 까닭입니다 (공정거래위원회 1372, ${span(c.months)} 상담 ${c.n.toLocaleString("ko")}건. 특정 브랜드의 통계가 아닙니다).`);
    c.top.forEach((t, k) => out.push(`${k + 1}. ${t.ask} (‘${t.why}’ 상담 ${t.pct}%)`));
  } else out.push("", "브랜드마다 가격, 나에게 맞는 점, 맞지 않는 점을 확인해 주세요.");
  out.push("");
  if (sites.length) out.push(`AI들의 답은 ${sites.join(", ")} 같은 곳을 자주 참고했습니다. 거기에만 기대지 말고 각 브랜드의 공식 안내도 찾아봐 주세요.`);
  out.push("브랜드마다 한 줄씩 표로 정리하고, 확인한 주소를 붙여 주세요. 확인하지 못한 것은 짐작하지 말고 ‘모름’이라고 적어 주세요.");
  out.push("끝에는 ‘모름’이라고 적은 것을 그 회사나 지점에 그대로 보낼 수 있는 질문 문장으로 바꿔 적어 주세요. 법이나 정부가 정한 기준이 있으면 주소와 함께 따로 적어 주세요.");
  return out.join("\n");
}
const helpAddress = (key, picks) => "#" + ["help", key, ...(picks || []).map((b) => b.slug)].map(encodeURIComponent).join("/");
function namesCard(d, picks, chosen) {
  const box = el("div", "card"), list = el("ul", "names"), n = d.ais.length, all = sum(d.trials), go = (next) => { location.replace(helpAddress(d.key, next)); };
  box.append(el("h2", "", "3. 견줄 이름"));
  box.append(el("p", "soft", (chosen ? "직접 바꾼 이름입니다. " : `AI ${n}곳 중 ${AIS}곳 이상이 한 번이라도 말한 이름을 많이 나온 순서로 골랐습니다. `) + "품질이나 가격을 본 것이 아닙니다."));
  if (n < USUAL) box.append(el("p", "soft", `이번 자료에는 AI ${USUAL}곳 중 ${n}곳의 답만 들어 있습니다.`));
  if (picks.length < FEWEST) box.append(el("p", "note", (chosen ? "" : shortage(d, picks.length) + " ") + `아래 ‘이름 더하기’에서 ${chosen ? "하나 더" : `${FEWEST}개부터 ${MOST}개까지 직접`} 골라 주세요.`));
  if (scattered(d)) box.append(el("p", "note", `이 분야는 AI의 답이 제각각입니다. 가장 많이 나온 이름도 ${all}번 중 ${Math.max(...d.brands.map(total))}번뿐이라, 이름보다 내 조건을 먼저 정하는 편이 낫습니다.`));
  for (const b of picks) {
    const li = el("li"), bar = el("span", "part"), silent = d.ais.filter((_, k) => !b.mentions[k]).map((a) => a.name);
    bar.append(el("i"));
    bar.firstChild.style.width = total(b) / all * 100 + "%";
    li.append(el("b", "", b.name), el("span", "soft", `${all}번 중 ${total(b)}번 · ` + (silent.length ? `${n}곳 중 ${spoke(b)}곳 (${silent.join(", ")} 0번)` : `${n}곳 모두`)), bar);
    if (picks.length > FEWEST || (chosen && picks.length < FEWEST)) {
      const out = el("button", "", "빼기", { type: "button", ariaLabel: `${b.name} 빼기` });
      out.onclick = () => go(picks.filter((x) => x !== b));
      li.append(out);
    }
    list.append(li);
  }
  box.append(list);
  const rest = d.brands.filter((b) => !picks.includes(b));
  if (picks.length < MOST && rest.length) {
    const label = el("label", "more", "이름 더하기"), s = el("select");
    options(s, [["", "고르세요"], ...rest.map((b) => [b.slug, `${b.name} (${total(b)}번)`])], "");
    s.onchange = () => { const b = rest.find((x) => x.slug === s.value); if (b) go([...picks, b]); };
    label.append(s);
    box.append(label);
  } else box.append(el("p", "soft", `다른 이름을 넣으려면 하나를 먼저 빼세요. ${FEWEST}개부터 ${MOST}개까지 견줄 수 있습니다.`));
  return box;
}
function questionCard(d, picks, c) {
  const box = el("div", "card"), text = el("div", "ask"), row = el("div", "row"), b = el("button", "main", "질문 복사", { type: "button" });
  if (picks.length < FEWEST) {                          // 견줄 이름이 둘이 안 되면 단추는 보이되 눌리지 않고, 까닭을 늘 적어 둔다
    const why = el("p", "note", `이름을 ${FEWEST}개 이상 고르면 질문을 복사하고 둘을 견줄 수 있습니다 (지금 ${picks.length}개).`, { id: "help-why" });
    const duelOff = el("button", "", "앞의 둘만 자세히 견주기", { type: "button" });
    for (const x of [b, duelOff]) { x.setAttribute("aria-disabled", "true"); x.setAttribute("aria-describedby", "help-why"); }
    $("help-wish").oninput = () => { wish = $("help-wish").value.trim(); };
    row.append(b, duelOff);
    box.append(el("h2", "", "4. 붙여 넣을 질문"), why, row);
    return box;
  }
  const write = () => { text.textContent = question(d, picks, c, wish); };
  write();
  $("help-wish").oninput = () => { wish = $("help-wish").value.trim(); write(); };
  b.onclick = () => copy(b, text.textContent);
  row.append(b, el("a", "", "앞의 둘만 자세히 견주기", { href: address(d.key, picks[0].slug, picks[1].slug) }));
  box.append(el("h2", "", "4. 붙여 넣을 질문"), el("p", "soft", "복사해서 평소 쓰는 AI나 매장 상담 창에 붙여 넣으세요."), row, text);
  return box;
}
/* 지점에 보낼 문의문 (헬스장만). 휴대폰 시험을 통과하기 전에는 주소에 ?visit 를 붙였을 때만 보인다 */
const visitOpen = (key) => key === FIRST && new URLSearchParams(location.search).has("visit");
const visitText = (name) => ["안녕하세요. " + (name ? name + " " : "") + "등록 전에 세 가지를 확인하고 싶습니다.",
  "1. 제 사정으로 중도 해지하면 환급액은 어떻게 계산하나요? (이용분 차감 기준·위약금 포함)",
  "2. 담당 강사가 바뀌면 대체 수업은 어떻게 받고, 환급은 어떤 경우에 되나요?",
  "3. 예약 취소는 언제까지 가능하고, 늦으면 횟수가 차감되나요?",
  "환불 기준이 적힌 안내도 함께 보내 주시면 감사하겠습니다."].join("\n");
function visitCard(picks) {
  const box = el("div", "card"), row = el("div", "row"), b = el("button", "main", "지점에 보낼 문의문 복사 (시범)", { type: "button" });
  const label = el("label", "more", "보낼 곳"), s = el("select"), text = el("textarea", "ask", undefined, { readOnly: true, rows: 12, ariaLabel: "지점에 보낼 문의문" }), help = el("p", "note", "길게 눌러 복사하세요", { hidden: true });
  const write = () => { text.value = visitText(s.value); help.hidden = true; };
  options(s, [["", "이름 없이"], ...picks.map((p) => [p.name, p.name])], "");
  s.onchange = write;
  write();
  b.onclick = async () => { if (!await copy(b, text.value)) { help.hidden = false; text.focus(); text.select(); } };
  label.append(s);
  row.append(b);
  box.append(el("h2", "", "등록 전에 지점에 물어보세요"), label, row, el("p", "soft", "등록 전에 지점 한 곳에 보내는 문장입니다. 이 헬스장을 추천한다는 뜻이 아닙니다."), help, text);
  return box;
}
function checkCard(d, c) {
  const box = el("div", "card"), list = el("ol", "check");
  box.append(el("h2", "", "5. 먼저 확인할 것"));
  if (!c) { box.append(el("p", "soft", "이 분야와 맞는 소비자상담 자료가 없거나 너무 적어, 상담 까닭은 보여 드리지 않습니다.")); return box; }
  box.append(el("p", "soft", `${span(c.months)} 전국 소비자상담에서 이 품목을 상담한 ${c.n.toLocaleString("ko")}건의 까닭입니다. 회사 이름은 자료에 없어, 위 브랜드에 대한 상담이 아닙니다.` + (c.few ? " 상담이 적어 참고만 하세요." : "")));
  for (const t of c.top) {
    const li = el("li"), bar = el("span", "part");
    bar.append(el("i"));
    bar.firstChild.style.width = t.pct + "%";
    li.append(el("b", "", `${t.why} ${t.pct}%`), el("span", "soft", ` ${t.n.toLocaleString("ko")}건 · 모든 품목은 ${t.all}%`), bar, el("span", "do", t.check));
    list.append(li);
  }
  box.append(list, el("p", "soft", `센 품목: ${c.items.join(", ")}. 단순 문의는 순서에서 뺐습니다. 자료: 공정거래위원회 1372 소비자상담 (공공데이터포털). 확인할 것은 이 화면이 쓴 말입니다.`));
  return box;
}
/* 1. AI마다 가장 자주 말한 이름. 한 AI 안에서 가장 많은 횟수가 둘 이상의 이름에 같으면 그 AI 는 어느 쪽으로도 세지 않고 '같은 횟수' 로 적는다 */
function firsts(d) {
  const top = d.ais.map((_, k) => { const m = Math.max(...d.brands.map((b) => b.mentions[k])); return m ? d.brands.filter((b) => b.mentions[k] === m) : []; });
  const solo = (b) => top.filter((t) => t.length === 1 && t[0] === b).length;
  const lead = [...d.brands].sort((p, q) => solo(q) - solo(p) || total(q) - total(p))[0], same = (b) => b === lead || akin(b.name, lead.name);
  const off = top.map((t, k) => ({ ai: d.ais[k].name, b: t[0], one: t.length === 1 })).filter((x) => x.one && !same(x.b));
  const times = (b) => off.filter((x) => x.b === b).length;
  const rival = (off.length ? off.map((x) => x.b).sort((p, q) => times(q) - times(p) || total(q) - total(p))
    : d.brands.filter((b) => !same(b)).sort((p, q) => total(q) - total(p)))[0];
  return { top, same, lead, rival, off, n: top.filter((t) => t.length).length, agree: top.filter((t) => t.length === 1 && same(t[0])).length, tied: top.filter((t) => t.length > 1).length };
}
function firstsCard(d) {
  const box = el("div", "card"), list = el("ul", "ais"), row = el("div", "row"), x = d.brands.length < FEWEST ? null : firsts(d);
  box.append(el("h2", "", `1. AI ${d.ais.length}곳이 가장 자주 말한 이름`));
  if (!x || x.n < 2 || !x.rival) { box.append(el("p", "soft", "이 분야는 이번 자료에 견줄 답이 모자랍니다.")); return box; }
  box.append(el("p", "say", !x.agree ? `AI ${x.n}곳이 가장 자주 말한 이름이 하나로 모이지 않았어요`
    : x.off.length ? `AI ${x.n}곳 중 ${x.agree}곳은 ‘${x.lead.name}’, ${x.off.length}곳은 다른 이름을 가장 자주 말했어요`
    : x.agree === x.n ? `AI ${x.n}곳 모두 ‘${x.lead.name}’ 쪽을 가장 자주 말했어요`
    : `AI ${x.n}곳 중 ${x.agree}곳이 ‘${x.lead.name}’ 쪽을 가장 자주 말했어요`));
  x.top.forEach((t, k) => {
    const li = el("li"), names = t.slice(0, 3).map((b) => b.name).join(" · ") + (t.length > 3 ? ` 외 ${t.length - 3}` : "");
    li.append(el("span", "soft", d.ais[k].name), el("b", "", t.length ? names : "이름을 말하지 않음"));
    if (t.length) li.append(el("span", "soft", `${d.trials[k]}번 중 ${t[0].mentions[k]}번` + (t.length > 1 ? " · 같은 횟수" : x.same(t[0]) ? "" : " · 다른 이름")));
    list.append(li);
  });
  row.append(el("a", "go", `‘${x.lead.name}’ 대 ‘${x.rival.name}’ 대결 보기`, { href: address(d.key, x.lead.slug, x.rival.slug) }));
  box.append(list, row, el("p", "soft", "같은 질문을 여러 번 물어 답에 나온 횟수만 센 것이라, 좋다는 평가가 아닙니다. 횟수가 적으면 우연일 수 있습니다."));
  return box;
}
/* 2. 그 답이 참고한 곳. 같은 곳의 다른 주소는 하나로 묶고, 누구나 글을 올리는 곳(블로그 · 영상 · 커뮤니티)은 표시한다 — 아래 목록에 있는 곳만 그렇게 센다 */
const SITE_KO = { "blog.naver.com": "네이버 블로그", "m.blog.naver.com": "네이버 블로그", "cafe.naver.com": "네이버 카페", "product.shopping.naver.com": "네이버 쇼핑", "youtube.com": "유튜브",
  "reddit.com": "레딧", "a-ha.io": "아하", "instagram.com": "인스타그램", "namu.wiki": "나무위키", "arca.live": "아카라이브", "clien.net": "클리앙", "brunch.co.kr": "브런치", "v.daum.net": "다음 뉴스", "genrank.com": "GenRank.com" };
const ANYONE = ["blog.naver.com", "m.blog.naver.com", "cafe.naver.com", "youtube.com", "reddit.com", "a-ha.io", "instagram.com", "namu.wiki", "arca.live", "clien.net", "brunch.co.kr", "note.com", "m.ruliweb.com", "en.wikipedia.org"];
const anyone = (domain) => ANYONE.includes(domain) || /\.(tistory|blogspot)\.com$/.test(domain);
function cited(d) {
  const rows = new Map();
  for (const s of d.sites) {
    const name = SITE_KO[s.domain] || s.domain, r = rows.get(name) || { name, n: 0, anyone: anyone(s.domain) };
    r.n += sum(Object.values(s.by));
    rows.set(name, r);
  }
  return [...rows.values()].filter((r) => r.n > 0).sort((p, q) => q.n - p.n);
}
function sitesCard(d) {
  const rows = cited(d), box = el("div", "card"), list = el("ol", "check"), all = sum(rows.map((r) => r.n));
  box.append(el("h2", "", "2. 그 답이 참고한 곳"));
  if (!all) { box.append(el("p", "soft", "이 분야는 답이 참고한 곳의 자료가 없습니다.")); return box; }
  box.append(el("p", "say", `가장 많이 참고한 곳은 ${rows[0].name}`));
  for (const r of rows.slice(0, 5)) {
    const li = el("li"), bar = el("span", "part");
    bar.append(el("i"));
    bar.firstChild.style.width = r.n / rows[0].n * 100 + "%";
    li.append(el("b", "", r.name), el("span", "soft", ` ${r.n.toLocaleString("ko")}번` + (r.anyone ? " · 누구나 글을 올리는 곳" : "")), bar);
    list.append(li);
  }
  box.append(list);
  const share = Math.round(sum(rows.filter((r) => r.anyone).map((r) => r.n)) / all * 100);
  if (share >= 30) box.append(el("p", "note", `참고한 횟수의 ${share}%가 블로그 · 영상 · 커뮤니티처럼 누구나 글을 올리는 곳입니다. 광고나 협찬 글이 섞여 있을 수 있으니 공식 안내도 함께 확인하세요.`));
  box.append(el("p", "soft", `이 분야에서 자주 나온 이름 ${d.brands.length}개를 말한 답이 참고한 횟수를 더했습니다 (자주 참고한 ${d.sites.length}곳까지). 한 답이 여러 이름을 말하면 겹쳐 세고, 순위에 넣지 않는 AI의 답도 들어 있습니다.`));
  return box;
}
/* 첫 화면 맨 위: AI들의 답이 가장 갈린 분야. 분야 파일을 모두 읽어야 해서 화면을 먼저 그린 뒤 채운다. 읽지 못한 분야는 빼고, 갈린 분야가 없으면 칸을 숨긴다 */
function kinds(d) {
  const seen = [];
  for (const t of firsts(d).top) if (t.length === 1 && !seen.some((b) => b === t[0] || akin(b.name, t[0].name))) seen.push(t[0]);
  return seen.length;
}
async function showSplit() {
  const all = (await Promise.all(index.categories.map((c) => category(c.key).catch(() => null)))).filter((d) => d && d.brands.length >= FEWEST);
  const rows = all.map((d) => ({ d, n: kinds(d) })).filter((r) => r.n > 1).sort((p, q) => q.n - p.n).slice(0, 5), row = el("div", "row");
  if (!rows.length) return;
  for (const r of rows) row.append(el("a", "go", `${r.d.name} · ${r.n}가지`, { href: helpAddress(r.d.key) }));
  $("split").replaceChildren(el("h2", "", "AI들의 답이 가장 갈린 분야"), el("p", "soft", `AI ${USUAL}곳이 가장 자주 말한 이름이 몇 가지로 갈렸는지 센 것입니다. 누르면 아래에 그 분야가 열립니다.`), row);
  $("split").hidden = false;
}
async function showHelp(key, slugs) {
  const [d, c] = await Promise.all([category(key), advice(key)]);
  const chosen = [...new Set(slugs)].map((s) => d.brands.find((b) => b.slug === s)).filter(Boolean).slice(0, MOST), auto = common(d);
  // 처음에 넣어 줄 이름이 둘 이상이면 전과 같다 (주소에 이름이 둘 이상 있을 때만 직접 고른 것으로 본다). 둘이 안 되면 하나만 고른 상태도 그대로 보여 준다
  const mine = chosen.length >= FEWEST || (chosen.length > 0 && auto.length < FEWEST);
  options($("help-cat"), index.categories.map((x) => [x.key, x.name]), key);
  const picks = mine ? chosen : auto;
  $("look").replaceChildren(firstsCard(d), sitesCard(d));
  $("helper").replaceChildren(namesCard(d, picks, mine), questionCard(d, picks, c), ...(visitOpen(key) ? [visitCard(picks)] : []), checkCard(d, c));
}
const helpLink = (d) => el("a", "", `‘${d.name}’ 고를 때 물어볼 질문 보기`, { href: helpAddress(d.key) });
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
  row.append(b, helpLink(d), el("a", "", `GenRank.com에서 ‘${d.name}’ 순위 보기`, { href: "https://www.genrank.com/ko-kr/c/" + d.key, target: "_blank", rel: "noopener" }));
  return row;
}
async function copy(button, text) {
  const was = button.textContent;
  let done = true;
  try { await navigator.clipboard.writeText(text); } catch { done = false; }
  button.textContent = done ? "복사했어요" : "복사하지 못했어요";
  setTimeout(() => { button.textContent = was; }, 1800);
  return done;
}

/* 둘이 견주기 */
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
  $("result").replaceChildren(result(d, i, j));
}
async function randomDuel() {
  const d = await category(any(index.categories).key), i = Math.floor(Math.random() * d.brands.length);
  const j = (i + 1 + Math.floor(Math.random() * (d.brands.length - 1))) % d.brands.length;
  location.hash = address(d.key, d.brands[i].slug, d.brands[j].slug);
}

/* 한쪽 이름이 다른 쪽에 들어 있으면(하기스 · 하기스 네이처메이드) 같은 브랜드로 본다 */
const plain = (s) => s.toLowerCase().replace(/[^0-9a-z가-힣]/g, "");
const akin = (a, b) => plain(a).includes(plain(b)) || plain(b).includes(plain(a));

function fail(e) {
  $("problem").textContent = (e && e.message || "문제가 생겼습니다") + ". 새로고침해 주세요.";
  $("problem").hidden = false;
}
async function route() {
  $("problem").hidden = true;
  let p;
  try { p = location.hash.slice(1).split("/").map(decodeURIComponent); } catch { p = []; }
  const at = p[0] === "duel" ? "duel" : "help", known = (k) => index.categories.some((c) => c.key === k);       // 예전 주소(#quiz)는 첫 화면으로
  for (const x of ["help", "duel"]) { $(x).hidden = x !== at; $("tab-" + x).setAttribute("aria-pressed", String(x === at)); }
  $("board").hidden = at !== "duel";
  try {
    if (at === "duel") await showDuel(known(p[1]) ? p[1] : index.categories[0].key, p[2], p[3]);
    else await showHelp(known(p[1]) ? p[1] : known(FIRST) ? FIRST : index.categories[0].key, p.slice(2));
  } catch (e) { fail(e); }
}
async function begin() {
  try { index = await read("index.json"); } catch (e) { return fail(e); }
  $("source").textContent = `출처: GenRank.com · ${index.window[0]} 주부터 ${index.window[1]} 주까지, 한국어 질문에 대한 AI 답변`;
  for (const x of ["help", "duel"]) $("tab-" + x).onclick = () => { location.hash = "#" + x; };
  $("help-cat").onchange = () => { location.hash = helpAddress($("help-cat").value); };
  $("shuffle").onclick = () => randomDuel().catch(fail);
  const go = () => { location.hash = address($("pick-cat").value, $("pick-a").value, $("pick-b").value); };
  $("pick-cat").onchange = () => { location.hash = address($("pick-cat").value, "", ""); };
  $("pick-a").onchange = $("pick-b").onchange = go;
  addEventListener("hashchange", route);
  route();
  showSplit().catch(() => {});
}
begin();
