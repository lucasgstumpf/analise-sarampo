// Recorte de tempo do mapa de casos de 2025-2026: uma barra de meses com início e fim (sem animação).
// Pontos fora do recorte ficam invisíveis. O Python troca __DADOS__ por: meses, rótulos, o índice do mês de
// cada ponto (um vetor por traço de pontos, na ordem dos traços depois do mapa de fundo) e o recorte inicial.
(function () {
  const D = __DADOS__;
  const raiz = document.currentScript.previousElementSibling;
  const gd = raiz.closest("section").querySelector(".plotly-graph-div");
  const n = D.meses.length;
  let ini = D.recorte[0], fim = D.recorte[1];

  raiz.innerHTML = `
    <div class="mu-controle">
      <div class="mu-barra">
        <div class="mu-trilho"></div>
        <div class="mu-selecao"></div>
        <div class="mu-alca" data-alca="ini" title="Início do recorte"></div>
        <div class="mu-alca" data-alca="fim" title="Fim do recorte"></div>
        <div class="mu-anos"></div>
      </div>
      <div class="mu-rotulo"><div class="mu-mes"></div><div class="mu-recorte"></div></div>
    </div>`;
  const $ = (s) => raiz.querySelector(s);
  const barra = $(".mu-barra");
  const pos = (i) => (100 * i) / (n - 1);

  D.meses.forEach((m, i) => {
    if (m.endsWith("-01") || m.endsWith("-07")) {
      const t = document.createElement("span");
      t.style.left = pos(i) + "%";
      t.textContent = D.rotulos[i];
      $(".mu-anos").appendChild(t);
    }
  });

  function desenhar() {
    $(".mu-selecao").style.left = pos(ini) + "%";
    $(".mu-selecao").style.width = pos(fim) - pos(ini) + "%";
    $('[data-alca="ini"]').style.left = pos(ini) + "%";
    $('[data-alca="fim"]').style.left = pos(fim) + "%";
    $(".mu-mes").textContent = `${D.rotulos[ini]} a ${D.rotulos[fim]}`;
    const total = D.pontos.flat().filter((i) => i >= ini && i <= fim).length;
    $(".mu-recorte").textContent = `${total} casos no recorte`;
    const opac = D.pontos.map((v) => v.map((i) => (i >= ini && i <= fim ? 1 : 0)));
    const tracos = D.pontos.map((_, k) => k + 1);
    if (window.Plotly && gd._fullData) Plotly.restyle(gd, { "marker.opacity": opac }, tracos);
  }

  function indice(ev) {
    const r = barra.getBoundingClientRect();
    return Math.round(Math.min(1, Math.max(0, (ev.clientX - r.left) / r.width)) * (n - 1));
  }

  let arrastando = null;
  barra.addEventListener("pointerdown", (ev) => {
    const i = indice(ev);
    arrastando = ev.target.dataset.alca || (Math.abs(i - ini) <= Math.abs(i - fim) ? "ini" : "fim");
    barra.setPointerCapture(ev.pointerId);
    mover(i);
    ev.preventDefault();
    ev.stopPropagation();
  });
  barra.addEventListener("pointermove", (ev) => { if (arrastando) mover(indice(ev)); });
  barra.addEventListener("pointerup", () => { arrastando = null; });

  function mover(i) {
    if (arrastando === "ini") ini = Math.min(i, fim);
    else fim = Math.max(i, ini);
    desenhar();
  }

  desenhar();
  // o gráfico pode terminar de desenhar depois deste script: aplica o recorte de novo quando estiver pronto
  setTimeout(desenhar, 500);
})();
