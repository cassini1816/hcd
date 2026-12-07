/*
 * Cadastro de família em etapas (como no Cadastro de Pretendentes da Cohapar).
 *
 * - Mostra uma etapa por vez (sem JavaScript, todas aparecem em sequência).
 * - Campos condicionais: data-depende="nome=valor" (ex.: valor do aluguel só se "Alugada").
 *   Campos ocultos ficam desabilitados: não são validados nem enviados.
 * - Componentes familiares: adicionar e remover pessoas (formset do Django).
 * - Soma da renda formal + informal.
 */
(() => {
  "use strict";
  const form = document.querySelector("form[data-cadastro]");
  if (!form) return;

  const etapas = [...form.querySelectorAll("[data-etapa]")];
  const nav = form.querySelector("[data-etapas]");
  const btAnterior = form.querySelector("[data-etapa-anterior]");
  const btProxima = form.querySelector("[data-etapa-proxima]");
  let atual = 1;

  // ------------------------------------------------------------ etapas
  function irPara(n, focar = true) {
    atual = Math.min(Math.max(n, 1), etapas.length);
    etapas.forEach((sec) => { sec.hidden = Number(sec.dataset.etapa) !== atual; });
    nav.querySelectorAll("[data-ir-etapa]").forEach((b) => {
      const ativo = Number(b.dataset.irEtapa) === atual;
      b.toggleAttribute("aria-current", ativo);
      if (ativo) b.setAttribute("aria-current", "step");
    });
    btAnterior.hidden = atual === 1;
    btProxima.hidden = atual === etapas.length;
    if (focar) {
      etapas[atual - 1].querySelector("h2").focus();
      window.scrollTo({ top: form.offsetTop - 8 });
    }
  }

  function camposAtivos(raiz) {
    return [...raiz.querySelectorAll("input, select, textarea")].filter((el) => !el.disabled && el.type !== "hidden");
  }

  /** Primeiro campo inválido (pela validação do navegador) dentro de raiz. */
  function primeiroInvalido(raiz) {
    return camposAtivos(raiz).find((el) => !el.checkValidity());
  }

  function etapaDe(el) {
    return Number(el.closest("[data-etapa]")?.dataset.etapa || 1);
  }

  function mostrarInvalido(el) {
    irPara(etapaDe(el), false);
    el.reportValidity();
    el.focus();
  }

  nav.hidden = false;
  btProxima.addEventListener("click", () => {
    const invalido = primeiroInvalido(etapas[atual - 1]);
    if (invalido) return mostrarInvalido(invalido);
    irPara(atual + 1);
  });
  btAnterior.addEventListener("click", () => irPara(atual - 1));
  nav.addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-ir-etapa]");
    if (b) irPara(Number(b.dataset.irEtapa));
  });

  // Validação antes do envio (o form tem novalidate porque campos de etapas ocultas
  // não podem receber foco). Roda na captura, antes do envio do offline.js.
  form.addEventListener("submit", (ev) => {
    const invalido = primeiroInvalido(form);
    if (invalido) {
      ev.preventDefault();
      ev.stopImmediatePropagation();
      mostrarInvalido(invalido);
    }
  }, true);

  // Erros vindos do servidor: abre a etapa do primeiro campo com erro.
  function abrirEtapaComErro() {
    const comErro = form.querySelector('[aria-invalid="true"], .campo--erro');
    if (comErro) irPara(etapaDe(comErro), false);
    return comErro;
  }
  form.addEventListener("cohapar:erros", () => {
    const el = abrirEtapaComErro();
    (el?.querySelector?.("input, select, textarea") || el)?.focus?.();
  });

  // ------------------------------------------------------------ campos condicionais
  function valoresDe(nome) {
    const els = [...form.querySelectorAll(`[name="${CSS.escape(nome)}"]`)];
    return els.flatMap((el) => {
      if (el.type === "checkbox" || el.type === "radio") return el.checked ? [el.value] : [];
      return [el.value];
    });
  }

  function atualizarDependencias() {
    form.querySelectorAll("[data-depende]").forEach((bloco) => {
      const [nome, valor] = bloco.dataset.depende.split("=");
      const visivel = valoresDe(nome).includes(valor) && !bloco.parentElement.closest("[data-depende][hidden]");
      bloco.hidden = !visivel;
      bloco.querySelectorAll("input, select, textarea").forEach((el) => {
        // Campos de pessoas removidas continuam desabilitados.
        el.disabled = !visivel || Boolean(el.closest("[data-componente].removido") && !el.matches("[data-remover-componente]"));
      });
    });
  }

  // "Não" em deficiência é exclusivo: marcar "Não" desmarca os tipos, e vice-versa.
  form.addEventListener("change", (ev) => {
    const el = ev.target;
    if (el.type === "checkbox" && el.name.endsWith("deficiencias")) {
      const grupo = form.querySelectorAll(`[name="${CSS.escape(el.name)}"]`);
      if (el.checked && el.value === "nao") grupo.forEach((o) => { if (o !== el) o.checked = false; });
      if (el.checked && el.value !== "nao") grupo.forEach((o) => { if (o.value === "nao") o.checked = false; });
    }
    atualizarDependencias();
    atualizarSomas();
  });
  form.addEventListener("input", atualizarSomas);

  // ------------------------------------------------------------ renda total
  const moeda = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  function atualizarSomas() {
    form.querySelectorAll("[data-soma]").forEach((p) => {
      const total = p.dataset.soma.split(" ").reduce((s, nome) => {
        const v = parseFloat(form.elements.namedItem(nome)?.value);
        return s + (Number.isFinite(v) ? v : 0);
      }, 0);
      p.querySelector("output").textContent = moeda.format(total);
    });
  }

  // ------------------------------------------------------------ componentes familiares
  const lista = form.querySelector("[data-lista-componentes]");
  const modelo = form.querySelector("template[data-modelo-componente]");
  const total = form.elements.namedItem("comp-TOTAL_FORMS");
  const semComponentes = form.querySelector("[data-sem-componentes]");

  function renumerar() {
    const visiveis = [...lista.querySelectorAll("[data-componente]:not(.removido)")];
    visiveis.forEach((fs, i) => { fs.querySelector("[data-numero-componente]").textContent = i + 1; });
    semComponentes.hidden = visiveis.length > 0;
  }

  function adicionarComponente(focar = true) {
    const indice = Number(total.value);
    const html = modelo.innerHTML.replaceAll("__prefix__", indice);
    const tmp = document.createElement("div");
    tmp.innerHTML = html; // conteúdo vem do próprio template do servidor
    const fs = tmp.firstElementChild;
    lista.append(fs);
    total.value = indice + 1;
    renumerar();
    atualizarDependencias();
    if (focar) fs.querySelector("input:not([type=hidden])")?.focus();
    return fs;
  }

  function removerComponente(fs) {
    fs.classList.add("removido");
    fs.hidden = true;
    const marcador = fs.querySelector("[data-remover-componente]");
    marcador.checked = true;
    fs.querySelectorAll("input, select, textarea").forEach((el) => {
      if (el !== marcador && el.name !== fs.querySelector('[name$="-id"]')?.name) el.disabled = true;
    });
    renumerar();
  }

  form.querySelector("[data-adicionar-componente]").addEventListener("click", () => adicionarComponente());
  lista.addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-botao-remover]");
    if (!b) return;
    const fs = b.closest("[data-componente]");
    const nome = fs.querySelector('[name$="-nome"]')?.value || "esta pessoa";
    if (confirm(`Remover ${nome} da composição familiar?`)) {
      removerComponente(fs);
      form.querySelector("[data-adicionar-componente]").focus();
    }
  });
  // Pessoas já marcadas para remoção (ex.: reenvio com erro).
  lista.querySelectorAll("[data-componente]").forEach((fs) => {
    if (fs.querySelector("[data-remover-componente]").checked) removerComponente(fs);
  });

  // Usado pelo offline.js ao reabrir um cadastro pendente: cria as linhas necessárias.
  form.addEventListener("cohapar:preparar-linhas", (ev) => {
    while (Number(total.value) < ev.detail.total) adicionarComponente(false);
  });
  // Usado pelo offline.js após guardar um cadastro novo: volta ao estado inicial.
  form.addEventListener("cohapar:limpo", () => {
    lista.replaceChildren();
    total.value = 0;
    renumerar();
    atualizarDependencias();
    atualizarSomas();
    irPara(1);
  });
  form.addEventListener("cohapar:preenchido", () => {
    lista.querySelectorAll("[data-componente]").forEach((fs) => {
      if (fs.querySelector("[data-remover-componente]").checked && !fs.classList.contains("removido")) removerComponente(fs);
    });
    atualizarDependencias();
    atualizarSomas();
  });

  // ------------------------------------------------------------ início
  atualizarDependencias();
  atualizarSomas();
  renumerar();
  const comErro = abrirEtapaComErro();
  if (!comErro) irPara(1, false);
})();
