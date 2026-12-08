/*
 * Ferramentas de acessibilidade (padrão gov.br / eMAG).
 *  - Alto contraste: classe "contraste" no <html>, salva no localStorage.
 *  - Tamanho do texto: font-size em % no <html> (o CSS usa rem, então tudo acompanha).
 *  - Atalhos: Alt+1 conteúdo, Alt+2 menu, Alt+3 busca (quando houver), Alt+4 rodapé.
 * A preferência salva é aplicada antes da pintura por templates/includes/_a11y_head.html.
 */
(() => {
  "use strict";
  const html = document.documentElement;
  const PASSOS = [90, 100, 112.5, 125, 137.5, 150, 175, 200];
  const anuncio = document.querySelector("[data-a11y-anuncio]");
  const botaoContraste = document.querySelector("[data-a11y-contraste]");

  function anunciar(texto) {
    if (!anuncio) return;
    anuncio.textContent = "";
    setTimeout(() => { anuncio.textContent = texto; }, 50); // força a releitura por leitores de tela
  }

  function salvar(chave, valor) {
    try { valor === null ? localStorage.removeItem(chave) : localStorage.setItem(chave, valor); } catch { /* sem localStorage */ }
  }

  // ---------------------------------------------------------------- alto contraste
  function aplicarContraste(ativo, avisar) {
    html.classList.toggle("contraste", ativo);
    botaoContraste?.setAttribute("aria-pressed", String(ativo));
    salvar("a11y-contraste", ativo ? "1" : null);
    if (avisar) anunciar(ativo ? "Alto contraste ativado." : "Alto contraste desativado.");
  }
  botaoContraste?.addEventListener("click", () => aplicarContraste(!html.classList.contains("contraste"), true));
  aplicarContraste(html.classList.contains("contraste"), false);

  // ---------------------------------------------------------------- tamanho do texto
  function passoAtual() {
    const atual = parseFloat(html.style.fontSize) || 100;
    const i = PASSOS.indexOf(atual);
    return i === -1 ? PASSOS.indexOf(100) : i;
  }
  document.querySelectorAll("[data-a11y-fonte]").forEach((botao) => {
    botao.addEventListener("click", () => {
      const direcao = Number(botao.dataset.a11yFonte);
      const i = direcao === 0 ? PASSOS.indexOf(100) : Math.min(Math.max(passoAtual() + direcao, 0), PASSOS.length - 1);
      const valor = PASSOS[i];
      html.style.fontSize = valor === 100 ? "" : `${valor}%`;
      salvar("a11y-fonte", valor === 100 ? null : String(valor));
      anunciar(`Tamanho do texto: ${String(valor).replace(".", ",")}%.`);
    });
  });

  // ---------------------------------------------------------------- atalhos Alt+1..4
  const busca = document.getElementById("busca");
  if (busca) document.querySelector("[data-atalho-busca]").hidden = false;
  const alvos = { 1: "conteudo", 2: "menu", 3: "busca", 4: "rodape" };

  function irPara(id) {
    const alvo = document.getElementById(id);
    if (!alvo) return false;
    if (!alvo.matches("a, button, input, select, textarea, [tabindex]")) alvo.setAttribute("tabindex", "-1");
    alvo.focus({ preventScroll: true });
    alvo.scrollIntoView({ block: "start" });
    return true;
  }

  document.addEventListener("keydown", (ev) => {
    if (!ev.altKey || ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
    const numero = (ev.code.match(/^(?:Digit|Numpad)([1-4])$/) || [])[1];
    if (numero && irPara(alvos[numero])) ev.preventDefault();
  });
  document.querySelectorAll("[data-atalho]").forEach((link) => {
    link.addEventListener("click", (ev) => {
      if (irPara(link.getAttribute("href").slice(1))) ev.preventDefault();
    });
  });
})();
