{
const $ = id => document.getElementById(id);
const esc = v => String(v).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const nf = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 0 });
const rs = v => "R$ " + nf.format(v);
const pct = (v, d = 0) => (v * 100).toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d }) + "%";
const sinal = v => (v > 0 ? "+" : "−") + pct(Math.abs(v));
const MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const nomeMes = m => `${MES[+m.slice(5) - 1]}/${m.slice(0, 4)}`;

/* Dica ao passar o mouse, tocar ou focar: qualquer elemento com data-dica */
const dica = $("dica");
const mostra = e => {
  const alvo = e.target.closest?.("[data-dica]");
  if (!alvo) { dica.style.opacity = 0; return; }
  dica.textContent = alvo.dataset.dica;
  const r = alvo.getBoundingClientRect(), w = dica.offsetWidth;
  const x = e.clientX ?? r.left + r.width / 2, y = e.clientY ?? r.top;
  dica.style.left = Math.max(8, Math.min(innerWidth - w - 8, x - w / 2)) + "px";
  dica.style.top = Math.max(8, y - dica.offsetHeight - 14) + "px";
  dica.style.opacity = 1;
};
for (const ev of ["pointermove", "pointerdown", "focusin"]) document.addEventListener(ev, mostra);
addEventListener("scroll", () => { dica.style.opacity = 0; }, { passive: true });

/* Capa: um ponto a cada mil contratações, um mês por coluna */
const meses = DADOS.meses;
const base = meses.slice(0, 6).reduce((s, m) => s + m.adm, 0) / 6;
const furos = $("furos");
let larguraAnterior = 0;
const desenhaFuros = () => {
  const W = furos.clientWidth;
  if (!W || W === larguraAnterior) return;
  larguraAnterior = W;
  const passo = W / meses.length, alto = Math.min(passo, Math.max(9, Math.min(13.5, (innerHeight - 520) / 27))), r = Math.min(passo, alto) * .37;
  const linhas = Math.ceil(Math.max(...meses.map(m => m.adm)) / 1000), topo = 44;
  const H = topo + linhas * alto + 30, chao = topo + linhas * alto;
  let s = "";
  meses.forEach((m, i) => {
    const cheios = Math.round(m.adm / 1000), alvo = Math.round(base / 1000), x = (i + .5) * passo;
    s += `<g class="c" style="animation-delay:${i * 14}ms" data-dica="${nomeMes(m.mes)}\n${nf.format(m.adm)} contratações\nsaldo de ${nf.format(m.saldo)} vagas">`;
    for (let k = 0; k < Math.max(cheios, alvo); k++) {
      const y = chao - (k + .5) * alto;
      s += k < cheios ? `<circle cx="${x}" cy="${y}" r="${r}" fill="#fff"/>`
        : `<circle cx="${x}" cy="${y}" r="${r * .8}" fill="none" stroke="#8fa0f5"/>`;
    }
    s += `<rect x="${i * passo}" y="${topo}" width="${passo}" height="${linhas * alto}" fill="transparent"/></g>`;
    if (m.mes.endsWith("-01")) s += `<text x="${i * passo}" y="${H - 6}">${m.mes.slice(0, 4)}</text>`;
  });
  /* ChatGPT foi lançado em 30/11/2022: linha entre novembro e dezembro */
  const x = (meses.findIndex(m => m.mes === "2022-12")) * passo;
  s += `<line x1="${x}" x2="${x}" y1="${topo - 24}" y2="${chao}" stroke="#ff8d85" stroke-width="2"/>
    <text x="${x + 8}" y="${topo - 13}" font-weight="700">30/11/2022: ChatGPT é lançado</text>`;
  furos.setAttribute("viewBox", `0 0 ${W} ${H}`);
  furos.setAttribute("height", H);
  furos.innerHTML = s;
};
new ResizeObserver(desenhaFuros).observe(furos);
desenhaFuros();

/* Colunas em HTML */
const colunas = (el, itens, fmt, rotulo, destaque = itens.length - 1) => {
  const max = Math.max(...itens.map(d => d[1]));
  el.innerHTML = itens.map(([k, v], i) =>
    `<div class="${i === destaque ? "fim" : ""}" tabindex="0" data-dica="${esc(k)}\n${fmt(v)} ${rotulo}"><b>${fmt(v)}</b><i style="height:${Math.max(0, v) / max * 78}%"></i><span>${esc(k)}</span></div>`).join("");
};

/* Carteira da profissão */
const cargos = DADOS.ocupacoes;
const slug = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const areas = [...new Set(cargos.map(c => c.area))].sort((a, b) => a.localeCompare(b, "pt"));
$("cargo").innerHTML = areas.map(a => `<optgroup label="${esc(a)}">${cargos.filter(c => c.area === a)
  .map(c => `<option value="${slug(c.nome)}">${esc(c.nome)}</option>`).join("")}</optgroup>`).join("");
const abre = c => {
  const anos = Object.entries(c.anos), [a0, v0] = anos[0], [a1, v1] = anos.at(-1);
  const h = c.sexo.Homem, m = c.sexo.Mulher;
  /* Base pequena no primeiro ano faria a variação explodir (cientista de dados nasceu em 2023) */
  const varia = v0 >= 200 ? `${sinal(v1 / v0 - 1)} em relação a ${a0}` : `eram ${nf.format(v0)} em ${a0}`;
  const campos = [
    ["Cargo", c.nome],
    ["Salário mediano na contratação, em 2026", rs(c.mediana), "forte"],
    ["Contratações de janeiro a outubro de 2026", `${nf.format(v1)} (${varia})`],
    ["Onde a mediana é maior", c.ufs.map(([u, v]) => `${u} ${rs(v)}`).join(", ") || "amostra insuficiente"],
    ["Homens e mulheres", h && m ? `${rs(h)} e ${rs(m)}` : "amostra insuficiente para comparar"],
  ];
  $("campos").innerHTML = campos.map(([k, v, cl]) => `<div class="${cl || ""}"><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join("");
  $("selo").innerHTML = `CONFERIDO<small>${nf.format(c.n)} salários</small>`;
  $("selo").classList.remove("bate"); void $("selo").offsetWidth; $("selo").classList.add("bate");
  $("t-anos").textContent = `Contratações de janeiro a outubro, de ${a0} a ${a1}`;
  colunas($("c-anos"), anos, nf.format, "contratações");
  const max = Math.max(...c.idades.map(d => d[1]));
  $("c-idades").innerHTML = c.idades.length ? c.idades.map(([f, v]) =>
    `<div><span>${esc(f)}</span><span><i style="width:${v / max * 62}%"></i>${rs(v)}</span></div>`).join("") : "<p>Amostra insuficiente por idade.</p>";
};
const escolhe = () => {
  const c = cargos.find(d => slug(d.nome) === location.hash.replace("#cargo=", "")) || cargos.find(d => d.nome === "Cientista de dados");
  $("cargo").value = slug(c.nome); abre(c);
};
$("cargo").onchange = e => {
  history.replaceState(null, "", "#cargo=" + e.target.value);
  abre(cargos.find(c => slug(c.nome) === e.target.value));
};
$("copiar").onclick = async e => {
  const url = location.href.split("#")[0] + "#cargo=" + $("cargo").value, b = e.currentTarget;
  try { await navigator.clipboard.writeText(url); b.textContent = "Link copiado"; }
  catch { prompt("Copie o link:", url); }
  setTimeout(() => { b.textContent = "Copiar link desta carteira"; }, 2000);
};
escolhe();
addEventListener("hashchange", () => { if (location.hash.startsWith("#cargo=")) escolhe(); });
if (location.hash.startsWith("#cargo=")) $("profissao").scrollIntoView();

/* Achado 1 */
const tombo = m => colunas($("c-tombo"), DADOS.anos.map(a => [a.ano, a[m]]), nf.format, m === "adm" ? "contratações" : "vagas de saldo", m === "adm" ? 1 : 4);
const botoes = document.querySelectorAll(".troca button");
botoes.forEach(b => { b.onclick = () => { botoes.forEach(o => o.setAttribute("aria-pressed", o === b)); tombo(b.dataset.m); }; });
tombo("adm");

/* Achado 2: duas linhas, nomeadas na ponta */
const jovens = $("c-jovens");
const desenhaJovens = () => {
  const W = jovens.clientWidth, H = Math.max(260, Math.min(360, W * .55)), e = 8, d = 58, t = 30, b = 34;
  if (!W) return;
  const X = i => e + 12 + i * (W - e - d - 24) / 4, Y = v => t + (.31 - v) / .06 * (H - t - b);
  let s = [.26, .28, .3].map(v => `<line x1="0" x2="${W}" y1="${Y(v)}" y2="${Y(v)}" stroke="#dfe5f7"/><text x="${W}" y="${Y(v) - 5}" text-anchor="end" font-size="13" fill="#4a5488">${pct(v)}</text>`).join("");
  DADOS.anos.forEach((a, i) => { s += `<text x="${X(i)}" y="${H - 8}" text-anchor="middle" font-size="14" fill="#4a5488">${a.ano}</text>`; });
  for (const [k, cor, nome, dy] of [["jovens", "#1d35c9", "Toda a TI", -16], ["jovens_dev", "#d92b22", "Só desenvolvimento", 28]]) {
    const p = DADOS.anos.map((a, i) => [X(i), Y(a[k])]);
    s += `<polyline points="${p.join(" ")}" fill="none" stroke="${cor}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>`;
    p.forEach(([x, y], i) => { s += `<circle cx="${x}" cy="${y}" r="6" fill="${cor}" stroke="#fff" stroke-width="2"/><circle cx="${x}" cy="${y}" r="20" fill="transparent" data-dica="${nome}, ${DADOS.anos[i].ano}\n${pct(DADOS.anos[i][k], 1)}"/>`; });
    s += `<text x="${p[2][0]}" y="${p[2][1] + dy}" text-anchor="middle" font-size="16" font-weight="700" fill="#0d1440">${nome}: ${pct(DADOS.anos[0][k], 1)} → ${pct(DADOS.anos[4][k], 1)}</text>`;
  }
  jovens.setAttribute("viewBox", `0 0 ${W} ${H}`); jovens.setAttribute("height", H); jovens.innerHTML = s;
};
new ResizeObserver(desenhaJovens).observe(jovens);
desenhaJovens();

/* Achado 3 */
$("c-gap").innerHTML = DADOS.diferenca.map(d => {
  const x = v => (v - 3000) / 8000 * 100, dif = d.mulher / d.homem - 1;
  return `<div tabindex="0" data-dica="${d.faixa} anos\nHomens: ${rs(d.homem)}\nMulheres: ${rs(d.mulher)}"><span>${d.faixa}</span><span class="trilho"><u style="left:${x(d.mulher)}%;width:${x(d.homem) - x(d.mulher)}%"></u><i class="h" style="left:${x(d.homem)}%"></i><i class="m" style="left:${x(d.mulher)}%"></i></span><b>${sinal(dif)}</b></div>`;
}).join("");

/* Robô: respostas reais gravadas */
const PASSO = { guardrail_in: "Guarda da entrada", recall_memory: "Memória", planner: "Planejador", schema_agent: "Estrutura dos dados", sql_agent: "Escreve o SQL", approval_gate: "Aprovação", critic: "Executa e confere", memory_write: "Guarda na memória", viz_agent: "Escolhe o gráfico", narrative: "Redige" };
const respostas = DADOS.robo.respostas;
const limpa = t => t.replace(/\*\*/g, "").replace(/[\u00a0\u202f]/g, " ").replace(/[ \t]+\n/g, "\n").replace(/R\$(?=\d)/g, "R$ ").trim();
const abreFicha = i => {
  const r = respostas[i], ok = r.status === "answered";
  document.querySelectorAll("#perguntas button").forEach((b, k) => b.setAttribute("aria-pressed", k === i));
  $("ficha").innerHTML = `
    <ol class="passos">${r.caminho.map((p, k) => `<li style="animation-delay:${k * 70}ms" class="${!ok && p.no === "planner" ? "para" : p.ms > 300 && p.no !== "critic" ? "ia" : ""}" data-dica="${PASSO[p.no]}\n${p.ms < 1 ? "menos de 1" : nf.format(p.ms)} ms">${PASSO[p.no]}${!ok && p.no === "planner" ? ": recusa" : ""}</li>`).join("")}</ol>
    <p class="resposta">${esc(limpa(r.resposta))}</p>
    <div class="carimbo bate">${ok ? "CONFERIDO" : "RECUSADO"}<small>em ${String(r.segundos).replace(".", ",")} segundos</small></div>
    ${ok ? `<details><summary>Ver o SQL que rodou</summary><pre>${esc(r.sql)}</pre></details>` : ""}
    <p class="nota">Etapas em azul usam o modelo de linguagem; as claras são código. Gravado com ${esc(DADOS.robo.modelo)}.</p>`;
};
$("perguntas").innerHTML = respostas.map(r => `<button type="button">${esc(r.pergunta)}</button>`).join("");
document.querySelectorAll("#perguntas button").forEach((b, i) => { b.onclick = () => abreFicha(i); });
abreFicha(2);

/* O erro: 27 estados em ordem alfabética, corte na 20ª linha */
const UFS = "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split(" ");
$("estados").innerHTML = UFS.map((u, i) => `<span class="${u === "SP" ? "sp" : i >= 20 ? "fora" : ""}">${u}</span>`).join("") + "<p>Claros: o que o robô via. Tracejados: o que ficou de fora. São Paulo estava entre eles.</p>";

$("tabela").tBodies[0].innerHTML = meses.map(m => `<tr><td>${nomeMes(m.mes)}</td><td>${nf.format(m.adm)}</td><td>${nf.format(m.saldo)}</td></tr>`).join("");
}
