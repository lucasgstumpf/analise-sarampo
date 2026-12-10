// Controle do mapa de incidência por UF: uma barra de meses com o recorte (início e fim) e o mês
// exibido, botão de animação e alternância entre o mapa animado e os pequenos múltiplos do recorte.
// O Python troca __DADOS__ pelos dados (meses, matrizes mês × UF, contornos e cores).
(function () {
  const D = __DADOS__;
  const MAX_MULTIPLOS = 48;
  const raiz = document.currentScript.previousElementSibling;
  const slide = raiz.closest("section");
  const gd = slide.querySelector(".plotly-graph-div");
  const n = D.meses.length;

  let ini = D.recorte[0], fim = D.recorte[1], atual = ini;
  let modo = "animacao", timer = null;

  // ---- estrutura -----------------------------------------------------------------------------
  raiz.innerHTML = `
    <div class="mu-multiplos" hidden></div>
    <div class="mu-controle">
      <button class="mu-play" title="Animar o recorte">▶</button>
      <div class="mu-modos">
        <button data-modo="animacao" class="ativo">Animação</button>
        <button data-modo="multiplos">Pequenos múltiplos</button>
      </div>
      <div class="mu-barra">
        <div class="mu-trilho"></div>
        <div class="mu-selecao"></div>
        <div class="mu-alca" data-alca="ini" title="Início do recorte"></div>
        <div class="mu-alca" data-alca="fim" title="Fim do recorte"></div>
        <div class="mu-cabeca" title="Mês exibido"></div>
        <div class="mu-anos"></div>
      </div>
      <div class="mu-rotulo"><div class="mu-mes"></div><div class="mu-recorte"></div></div>
    </div>`;
  const $ = (s) => raiz.querySelector(s);
  const barra = $(".mu-barra"), multiplos = $(".mu-multiplos");
  const caixaGrafico = gd.closest(".cell-output-display") || gd.parentElement;
  caixaGrafico.after(multiplos);  // os pequenos múltiplos ocupam o lugar do mapa

  // marcas de ano na barra
  const anos = $(".mu-anos");
  D.meses.forEach((m, i) => {
    if (m.endsWith("-01")) {
      const a = Number(m.slice(0, 4));
      const t = document.createElement("span");
      t.style.left = pos(i) + "%";
      t.className = a % 2 === 0 ? "rotulado" : "";
      t.textContent = a % 2 === 0 ? a : "";
      anos.appendChild(t);
    }
  });

  function pos(i) { return (100 * i) / (n - 1); }

  // ---- desenho -------------------------------------------------------------------------------
  function desenharBarra() {
    $(".mu-selecao").style.left = pos(ini) + "%";
    $(".mu-selecao").style.width = pos(fim) - pos(ini) + "%";
    $('[data-alca="ini"]').style.left = pos(ini) + "%";
    $('[data-alca="fim"]').style.left = pos(fim) + "%";
    $(".mu-cabeca").style.left = pos(atual) + "%";
    $(".mu-cabeca").hidden = modo !== "animacao";
    $(".mu-play").disabled = modo !== "animacao";
    const recorte = `${D.rotulos[ini]} a ${D.rotulos[fim]}`;
    $(".mu-mes").textContent = modo === "animacao" ? D.rotulos[atual] : recorte;
    $(".mu-recorte").textContent = modo === "animacao" ? `recorte: ${recorte}` : `${fim - ini + 1} meses`;
  }

  function desenharMapa() {
    const cd = D.casos[atual].map((c, k) => [c, D.inc[atual][k]]);
    Plotly.restyle(gd, { z: [D.z[atual]], customdata: [cd] });
  }

  let chaveMultiplos = "";
  function desenharMultiplos() {
    const chave = `${ini}-${fim}`;
    if (chave === chaveMultiplos) return;
    chaveMultiplos = chave;
    const qtd = fim - ini + 1;
    if (qtd > MAX_MULTIPLOS) {
      multiplos.innerHTML = `<p class="mu-aviso">O recorte tem ${qtd} meses. Reduza para até
        ${MAX_MULTIPLOS} meses para ver um mapa por mês.</p>`;
      return;
    }
    // escolhe o número de colunas que deixa cada mapa o maior possível na área do gráfico
    const W = 1150, H = 420, ROT = 17, asp = D.caixa[3] / D.caixa[2];
    let melhor = { lado: 0, col: 1 };
    for (let c = 1; c <= qtd; c++) {
      const l = Math.ceil(qtd / c);
      const lado = Math.min(W / c - 8, (H / l - ROT) / asp);
      if (lado > melhor.lado) melhor = { lado, col: c };
    }
    const larg = Math.floor(melhor.lado);
    const vb = D.caixa.map((v) => v.toFixed(2)).join(" ");
    let html = `<div class="mu-grade" style="grid-template-columns: repeat(${melhor.col}, ${larg}px)">`;
    for (let i = ini; i <= fim; i++) {
      html += `<figure><div class="mu-mes-mini">${D.rotulos[i]}</div>
        <svg viewBox="${vb}" width="${larg}" height="${Math.round(larg * asp)}">`;
      D.caminhos.forEach((p, k) => {
        const inc = D.inc[i][k].toFixed(2).replace(".", ",");
        html += `<path d="${p}" fill="${D.cores[i][k]}"><title>${D.nomes[k]}, ${D.rotulos[i]}: ` +
          `${D.casos[i][k]} casos, ${inc} por 100 mil</title></path>`;
      });
      html += "</svg></figure>";
    }
    const leg = D.legenda.map(([c, r]) => `<span class="mu-classe"><i style="background:${c}"></i>${r}</span>`).join("");
    html += `</div><div class="mu-legenda"><span>casos por 100 mil hab.</span>${leg}</div>`;
    multiplos.innerHTML = html;
  }

  function atualizar(mudouMes) {
    desenharBarra();
    if (modo === "animacao") { if (mudouMes) desenharMapa(); }
    else desenharMultiplos();
  }

  // ---- interação na barra ----------------------------------------------------------------------
  function indice(ev) {
    const r = barra.getBoundingClientRect();
    return Math.round(Math.min(1, Math.max(0, (ev.clientX - r.left) / r.width)) * (n - 1));
  }

  let arrastando = null;
  barra.addEventListener("pointerdown", (ev) => {
    parar();
    const i = indice(ev);
    const alca = ev.target.dataset.alca;
    if (alca) arrastando = alca;
    else if (ev.target.classList.contains("mu-cabeca")) arrastando = "atual";
    else if (modo === "animacao" && i >= ini && i <= fim) arrastando = "atual";
    else arrastando = Math.abs(i - ini) <= Math.abs(i - fim) ? "ini" : "fim";
    barra.setPointerCapture(ev.pointerId);
    mover(i);
    ev.preventDefault();
    ev.stopPropagation();
  });
  barra.addEventListener("pointermove", (ev) => { if (arrastando) mover(indice(ev)); });
  barra.addEventListener("pointerup", () => { arrastando = null; });

  function mover(i) {
    const antes = atual;
    if (arrastando === "ini") ini = Math.min(i, fim);
    else if (arrastando === "fim") fim = Math.max(i, ini);
    else atual = Math.min(fim, Math.max(ini, i));
    atual = Math.min(fim, Math.max(ini, atual));
    atualizar(atual !== antes);
  }

  // ---- animação e modos ------------------------------------------------------------------------
  function parar() {
    clearInterval(timer);
    timer = null;
    $(".mu-play").textContent = "▶";
  }

  $(".mu-play").addEventListener("click", () => {
    if (timer) return parar();
    if (atual >= fim) { atual = ini; atualizar(true); }
    $(".mu-play").textContent = "❚❚";
    timer = setInterval(() => {
      if (atual >= fim) return parar();
      atual += 1;
      atualizar(true);
    }, 300);
  });

  raiz.querySelectorAll("[data-modo]").forEach((b) =>
    b.addEventListener("click", () => {
      parar();
      modo = b.dataset.modo;
      raiz.querySelectorAll("[data-modo]").forEach((x) => x.classList.toggle("ativo", x === b));
      caixaGrafico.style.display = modo === "animacao" ? "" : "none";
      multiplos.hidden = modo === "animacao";
      atualizar(true);
    }));

  desenharBarra();
  // abre nos pequenos múltiplos do recorte inicial; o botão "Animação" volta ao mapa animado
  raiz.querySelector('[data-modo="multiplos"]').click();
})();
