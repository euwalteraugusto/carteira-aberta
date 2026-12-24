/* Uma página por peça: ?peca=carrossel (padrão), ?peca=link, ?peca=perfil; ?pagina=3 mostra só uma */
const esc = v => String(v).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const nf = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 0 });
const rs = v => "R$ " + nf.format(v);
const pct = (v, d = 0) => (v * 100).toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d }) + "%";
const sinal = v => (v > 0 ? "+" : "−") + pct(Math.abs(v));
const anos = DADOS.anos, ini = anos[0], fim = anos.at(-1);

/* Um ponto a cada mil contratações, um mês por coluna */
const furos = (W, alto, { rotulos = true, fonte = 25 } = {}) => {
  const M = DADOS.meses, passo = W / M.length, r = Math.min(passo, alto) * .37;
  const base = Math.round(M.slice(0, 6).reduce((s, m) => s + m.adm, 0) / 6000);
  const n = Math.ceil(Math.max(...M.map(m => m.adm)) / 1000), topo = rotulos ? fonte * 2 : 0, chao = topo + n * alto;
  let s = "";
  M.forEach((m, i) => {
    const cheios = Math.round(m.adm / 1000);
    for (let k = 0; k < Math.max(cheios, base); k++)
      s += `<circle cx="${(i + .5) * passo}" cy="${chao - (k + .5) * alto}" ${k < cheios ? `r="${r}" fill="#fff"` : `r="${r * .8}" fill="none" stroke="#8fa0f5"`}/>`;
    if (rotulos && m.mes.endsWith("-01")) s += `<text x="${i * passo}" y="${chao + fonte * 1.4}" font-size="${fonte}" fill="#fff">${m.mes.slice(0, 4)}</text>`;
  });
  if (rotulos) {
    const x = M.findIndex(m => m.mes === "2022-12") * passo;
    s += `<line x1="${x}" x2="${x}" y1="0" y2="${chao}" stroke="#ff8d85" stroke-width="4"/><text x="${x + 14}" y="${fonte}" font-size="${fonte}" font-weight="700" fill="#fff">30/11/2022: ChatGPT é lançado</text>`;
  }
  return `<svg width="${W}" height="${chao + (rotulos ? fonte * 1.6 : 0)}">${s}</svg>`;
};

const colunas = (itens, destaque) => {
  const max = Math.max(...itens.map(d => d[1]));
  return `<div class="colunas">${itens.map(([k, v], i) => `<div class="${i === destaque ? "fim" : ""}"><b>${nf.format(v)}</b><i style="height:${v / max * 82}%"></i><span>${k}</span></div>`).join("")}</div>`;
};

const linhas = () => {
  const W = 912, H = 560, X = i => 24 + i * 196, Y = v => 60 + (.305 - v) / .05 * 430;
  let s = [.26, .28, .3].map(v => `<line x1="0" x2="${W}" y1="${Y(v)}" y2="${Y(v)}" stroke="#dfe5f7" stroke-width="2"/><text x="${W}" y="${Y(v) - 10}" text-anchor="end" font-size="26" fill="#4a5488">${pct(v)}</text>`).join("");
  anos.forEach((a, i) => { s += `<text x="${X(i)}" y="${H - 6}" text-anchor="${i ? "middle" : "start"}" ${i ? "" : 'dx="-24"'} font-size="29" fill="#4a5488">${a.ano}</text>`; });
  for (const [k, cor, nome, dy] of [["jovens", "#1d35c9", "Toda a TI", 56], ["jovens_dev", "#d92b22", "Só desenvolvimento", 58]]) {
    const p = anos.map((a, i) => [X(i), Y(a[k])]);
    s += `<polyline points="${p.join(" ")}" fill="none" stroke="${cor}" stroke-width="7" stroke-linejoin="round"/>` + p.map(([x, y]) => `<circle cx="${x}" cy="${y}" r="13" fill="${cor}" stroke="#fff" stroke-width="4"/>`).join("");
    s += `<text x="${p[2][0]}" y="${p[2][1] + dy}" text-anchor="middle" font-size="33" font-weight="700" fill="#0d1440" stroke="#fff" stroke-width="12" paint-order="stroke">${nome}: ${pct(ini[k], 1)} → ${pct(fim[k], 1)}</text>`;
  }
  return `<svg width="${W}" height="${H}">${s}</svg>`;
};

const halteres = () => `<div class="halteres">${DADOS.diferenca.map(d => {
  const x = v => (v - 3000) / 8000 * 100;
  return `<div><span>${d.faixa}</span><span class="trilho"><u style="left:${x(d.mulher)}%;width:${x(d.homem) - x(d.mulher)}%"></u><i class="h" style="left:${x(d.homem)}%"></i><i class="m" style="left:${x(d.mulher)}%"></i></span><b>${sinal(d.mulher / d.homem - 1)}</b></div>`;
}).join("")}</div>`;

const carteira = nome => {
  const c = DADOS.ocupacoes.find(o => o.nome === nome), a = Object.entries(c.anos);
  return `<div class="cartao"><dl id="campos">${[["Cargo", c.nome], ["Salário mediano na contratação, em 2026", rs(c.mediana), "forte"],
    ["Contratações de janeiro a outubro de 2026", `${nf.format(a.at(-1)[1])} (eram ${nf.format(a[0][1])} em ${a[0][0]})`],
    ["Onde a mediana é maior", c.ufs.slice(0, 2).map(([u, v]) => `${u} ${rs(v)}`).join(", ")],
    ["Dos 18 aos 24 anos", rs(c.idades[0][1])], ["Dos 30 aos 39 anos", rs(c.idades.find(i => i[0].startsWith("30"))[1])],
  ].map(([k, v, cl]) => `<div class="${cl || ""}"><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join("")}</dl><div class="carimbo">CONFERIDO<small>${nf.format(c.n)} salários</small></div></div>`;
};

const PASSO = { guardrail_in: "Guarda da entrada", recall_memory: "Memória", planner: "Planejador", schema_agent: "Estrutura dos dados", sql_agent: "Escreve o SQL", approval_gate: "Aprovação", critic: "Executa e confere", memory_write: "Guarda na memória", viz_agent: "Escolhe o gráfico", narrative: "Redige" };
const robo = i => {
  const r = DADOS.robo.respostas[i], t = r.resposta.replace(/\*\*/g, "").replace(/[\u00a0\u202f]/g, " ").replace(/R\$(?=\d)/g, "R$ ").trim();
  return `<div class="fala">${esc(r.pergunta)}</div><div class="ficha" style="margin-top:26px"><ol class="passos">${r.caminho.map(p => `<li class="${p.ms > 300 && p.no !== "critic" ? "ia" : ""}">${PASSO[p.no]}</li>`).join("")}</ol><p class="resposta">${esc(t)}</p><div class="carimbo">CONFERIDO<small>em ${String(r.segundos).replace(".", ",")} segundos</small></div></div>`;
};

const UFS = "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split(" ");
const estados = `<div class="estados">${UFS.map((u, i) => `<span class="${u === "SP" ? "sp" : i >= 20 ? "fora" : ""}">${u}</span>`).join("")}<p>Claros: o que o robô via. Tracejados: o que ficou de fora, com São Paulo no meio.</p></div>`;

const pg = (classe, corpo, fonte = "Fonte: Novo CAGED, janeiro a outubro") => `<section class="pg ${classe}"><div class="corpo">${corpo}</div><div class="pe"><span class="marca">Carteira Aberta</span><span>${fonte}</span></div></section>`;
const queda = 1 - anos[1].adm / ini.adm, volta = fim.adm / anos[1].adm - 1;

const PECAS = {
  carrossel: [
    pg("capa", `<h1>As contratações em TI começaram a cair antes do ChatGPT</h1><div><div class="carimbo" style="margin:30px 0 34px 8px">CONFERIDO<small>58 meses de dados oficiais</small></div></div>${furos(912, 14.6)}<p style="font-size:28px">Cada ponto cheio são mil contratações com carteira no mês. Os vazados são o que falta para a média do início de 2022.</p>`, "Fonte: Novo CAGED"),
    pg("branco", `<h2>2023 levou um quarto das contratações</h2><p>A queda foi de ${pct(queda)} em um ano. De lá até 2026, subiu ${pct(volta)}, mas este ano voltou a recuar.</p><div style="margin-top:50px">${colunas(anos.map(a => [a.ano, a.adm]), 1)}</div>`),
    pg("branco", `<h2>Os jovens não sumiram</h2><p>A fatia de 18 a 24 anos cresceu nas contratações de TI. Em desenvolvimento, área mais ligada a escrever código, encolheu um pouco.</p><div style="margin-top:50px">${linhas()}</div>`),
    pg("branco", `<h2>A diferença entre homens e mulheres abre depois dos 25</h2><p>Mediana de contratação de analista de desenvolvimento de sistemas em 2026. O dado não registra experiência.</p><p class="chave"><i class="h"></i>Homens <i class="m"></i>Mulheres</p><div style="margin-top:14px">${halteres()}</div>`),
    pg("papel", `<h2 style="margin-bottom:60px">Quanto pagam a um cientista de dados?</h2>${carteira("Cientista de dados")}`),
    pg("noite", `<h2 style="margin-bottom:32px">Quem faz as contas é um robô</h2>${robo(1)}<p style="font-size:29px">Resposta real, gravada. Em azul, IA. As claras são código.</p>`, "LangGraph, dbt, DuckDB, Redis"),
    pg("rubro", `<h2>Um dia ele errou com toda a confiança</h2><p>Perguntei qual estado vendia mais, em um teste com dados de vendas. Ele cravou Rio de Janeiro. Era São Paulo.</p><div style="margin:46px 0 14px">${estados}</div><p>Ele só lia as 20 primeiras linhas, em ordem alfabética. Agora a lista chega ordenada por valor, e o maior e o menor são calculados por código.</p>`, "Corrigido e testado"),
    pg("papel", `<h2>O que estes dados não provam</h2><ul><li><b>A causa.</b> Mostram quando mudou, não se foi a IA ou os juros.</li><li><b>PJ e informais.</b> A base só tem carteira assinada.</li><li><b>Quem já está empregado.</b> O salário é só o de contratação.</li><li><b>O nível da vaga.</b> Não há júnior nem sênior.</li></ul><p style="margin-top:52px;font-size:42px;line-height:1.25;font-weight:750">Abra a carteira da sua profissão: o link está no post.</p>`, "Projeto independente"),
  ],
  link: [`<section class="og capa"><div class="marca">Carteira Aberta</div><h1>As contratações em TI começaram a cair antes do ChatGPT</h1><div class="carimbo">CONFERIDO<small>58 meses</small></div>${furos(1080, 6.6, { fonte: 17 })}</section>`],
  perfil: [`<section class="perfil capa"><h1>Dados e IA que mostram as contas</h1><p>Carteira Aberta: 58 meses de emprego em TI, conferidos.</p>${furos(1584, 6.4, { rotulos: false })}</section>`],
};
const q = new URLSearchParams(location.search), peca = PECAS[q.get("peca") || "carrossel"];
document.body.insertAdjacentHTML("beforeend", q.get("pagina") ? peca[q.get("pagina") - 1] : peca.join(""));
