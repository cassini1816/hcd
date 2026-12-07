/*
 * Modo offline do MVP.
 *
 * - Registra o service worker (static/js/sw.js), que guarda as telas para uso sem internet.
 * - Formulários com data-offline="assentamento|familia" são enviados por JSON a /sincronizar/.
 *   Se não houver conexão, o cadastro vai para uma fila no IndexedDB deste aparelho.
 * - A fila é enviada automaticamente quando a conexão volta (ou pelo botão em Pendências).
 *
 * Validação: o servidor usa os mesmos formulários Django do cadastro online,
 * então nenhuma regra de negócio é duplicada aqui.
 */
(() => {
  "use strict";

  const DB_NOME = "cohapar-offline";
  const STORE = "fila";
  const CACHE_PAGINAS = "cohapar-paginas";
  const CHAVE_AVISO = "cohapar-aviso";
  const TEMPO_LIMITE_MS = 15000;
  const URL_SINCRONIZAR = document.body.dataset.urlSincronizar;
  const URL_PENDENCIAS = document.body.dataset.urlPendencias;

  // ---------------------------------------------------------------- IndexedDB
  function abrirDB() {
    return new Promise((resolve, reject) => {
      const req = indexedDB.open(DB_NOME, 1);
      req.onupgradeneeded = () => req.result.createObjectStore(STORE, { keyPath: "id" });
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  }

  async function operar(modo, acao) {
    const db = await abrirDB();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(STORE, modo);
      const req = acao(tx.objectStore(STORE));
      tx.oncomplete = () => resolve(req && req.result);
      tx.onerror = () => reject(tx.error);
    });
  }

  const fila = {
    listar: () => operar("readonly", (s) => s.getAll()),
    obter: (id) => operar("readonly", (s) => s.get(id)),
    salvar: (item) => operar("readwrite", (s) => s.put(item)),
    remover: (id) => operar("readwrite", (s) => s.delete(id)),
  };

  // ---------------------------------------------------------------- utilitários
  function novoUuid() {
    if (crypto.randomUUID) return crypto.randomUUID();
    const b = crypto.getRandomValues(new Uint8Array(16));
    b[6] = (b[6] & 0x0f) | 0x40;
    b[8] = (b[8] & 0x3f) | 0x80;
    const h = [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
    return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
  }

  function csrfToken() {
    const m = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : "";
  }

  function avisar(texto, tipo = "info") {
    const area = document.querySelector("[data-avisos]");
    if (!area) return;
    const p = document.createElement("p");
    p.className = `aviso aviso--${tipo}`;
    p.setAttribute("role", tipo === "error" ? "alert" : "status");
    p.textContent = texto; // textContent: nunca interpretar como HTML
    area.replaceChildren(p);
    area.scrollIntoView({ block: "nearest" });
  }

  function avisarNaProximaPagina(texto, tipo = "success") {
    sessionStorage.setItem(CHAVE_AVISO, JSON.stringify({ texto, tipo }));
  }

  function tituloDoItem(tipo, dados) {
    if (tipo === "assentamento") return `Assentamento ${dados.nome || "(sem nome)"} – ${dados.municipio || ""}`;
    return `Família ${dados.codigo_familiar || "(sem código)"} – ${dados["resp-nome"] || ""}`;
  }

  // ---------------------------------------------------------------- envio
  /** Envia um item ao servidor. Resultado: {ok:true,url} ou {ok:false,motivo,erros?}. */
  async function enviar(item) {
    const controle = new AbortController();
    const relogio = setTimeout(() => controle.abort(), TEMPO_LIMITE_MS);
    try {
      const resp = await fetch(URL_SINCRONIZAR, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken() },
        body: JSON.stringify({ tipo: item.tipo, uuid: item.id, dados: item.dados }),
        signal: controle.signal,
      });
      if (resp.status === 401 || resp.status === 403) return { ok: false, motivo: "sessao" };
      if (resp.status === 422) return { ok: false, motivo: "validacao", erros: (await resp.json()).erros };
      if (!resp.ok) return { ok: false, motivo: "servidor" };
      const corpo = await resp.json();
      return { ok: true, url: corpo.url };
    } catch {
      return { ok: false, motivo: "rede" };
    } finally {
      clearTimeout(relogio);
    }
  }

  let sincronizando = false;

  /** Envia toda a fila. Assentamentos primeiro, pois famílias podem depender deles. */
  async function sincronizarFila() {
    if (sincronizando || !navigator.onLine) return null;
    sincronizando = true;
    const resumo = { enviados: 0, comErro: 0, interrompido: null };
    try {
      const itens = (await fila.listar()).sort((a, b) =>
        a.tipo === b.tipo ? a.criadoEm.localeCompare(b.criadoEm) : a.tipo === "assentamento" ? -1 : 1);
      for (const item of itens) {
        const r = await enviar(item);
        if (r.ok) {
          await fila.remover(item.id);
          resumo.enviados++;
        } else if (r.motivo === "validacao") {
          await fila.salvar({ ...item, estado: "erro", erros: r.erros });
          resumo.comErro++;
        } else {
          resumo.interrompido = r.motivo;
          break;
        }
      }
    } finally {
      sincronizando = false;
      await atualizarContador();
    }
    return resumo;
  }

  function descreverResumo(r) {
    if (!r) return "Sem conexão. Os cadastros continuam guardados neste aparelho.";
    const partes = [];
    if (r.enviados) partes.push(`${r.enviados} cadastro(s) enviado(s)`);
    if (r.comErro) partes.push(`${r.comErro} com dados a corrigir`);
    if (r.interrompido === "sessao") partes.push("sua sessão expirou: entre novamente para continuar o envio");
    if (r.interrompido === "rede") partes.push("a conexão caiu durante o envio");
    if (r.interrompido === "servidor") partes.push("o servidor não respondeu corretamente; tente mais tarde");
    return partes.length ? partes.join("; ") + "." : "Nada pendente.";
  }

  // ---------------------------------------------------------------- formulários
  /** Lê o formulário; nomes repetidos (caixas de seleção múltipla) viram listas. */
  function lerFormulario(form) {
    const dados = {};
    for (const [nome, valor] of new FormData(form)) {
      if (nome === "csrfmiddlewaretoken") continue;
      if (nome in dados) dados[nome] = [].concat(dados[nome], valor);
      else dados[nome] = valor;
    }
    return dados;
  }

  function preencher(form, dados) {
    const total = Number(dados["comp-TOTAL_FORMS"] || 0);
    if (total) form.dispatchEvent(new CustomEvent("cohapar:preparar-linhas", { detail: { total } }));
    for (const el of form.elements) {
      // "versao" fica com o valor da página recém-aberta: a pessoa está revisando sobre os dados atuais.
      if (!el.name || el.name === "csrfmiddlewaretoken" || el.name === "versao") continue;
      const valor = dados[el.name];
      if (el.type === "checkbox" || el.type === "radio") {
        el.checked = [].concat(valor ?? []).includes(el.value);
      } else if (valor !== undefined && el.type !== "file") {
        el.value = valor;
      }
    }
    form.dispatchEvent(new CustomEvent("cohapar:preenchido", { bubbles: true }));
  }

  function limparErros(form) {
    form.querySelectorAll("[data-erro-campo]").forEach((p) => { p.textContent = ""; });
    form.querySelectorAll("[aria-invalid]").forEach((el) => el.removeAttribute("aria-invalid"));
    form.querySelectorAll(".campo--erro").forEach((el) => el.classList.remove("campo--erro"));
    const gerais = form.querySelector("[data-erros-gerais]");
    if (gerais) { gerais.hidden = true; gerais.textContent = ""; }
  }

  function mostrarErros(form, erros) {
    limparErros(form);
    if (!erros) return;
    const gerais = [];
    let primeiro = null;
    for (const [campo, msgs] of Object.entries(erros)) {
      const alvo = form.querySelector(`[data-erro-campo="${CSS.escape(campo)}"]`);
      if (!alvo) { gerais.push(...msgs); continue; }
      alvo.textContent = msgs.map((m) => `⚠️ ${m}`).join(" ");
      alvo.closest(".campo")?.classList.add("campo--erro");
      let input = form.elements.namedItem(campo);
      if (input instanceof RadioNodeList) input = input[0]; // grupo de caixas de seleção
      if (input) { input.setAttribute("aria-invalid", "true"); primeiro ||= input; }
    }
    const caixa = form.querySelector("[data-erros-gerais]");
    if (caixa) {
      const total = Object.keys(erros).length;
      caixa.textContent = `⚠️ Corrija ${total === 1 ? "o campo indicado" : `os ${total} campos indicados`} abaixo. ${gerais.join(" ")}`;
      caixa.hidden = false;
    }
    form.dispatchEvent(new CustomEvent("cohapar:erros"));
    (primeiro || caixa)?.focus();
  }

  async function incluirAssentamentosPendentes(form) {
    const select = form.elements.namedItem("assentamento");
    if (!select) return;
    const existentes = new Set([...select.options].map((o) => o.value));
    for (const item of await fila.listar()) {
      if (item.tipo !== "assentamento" || existentes.has(item.id)) continue;
      select.add(new Option(`${item.dados.nome} (${item.dados.municipio}) — ainda não enviado`, item.id));
    }
  }

  async function prepararFormulario(form) {
    const tipo = form.dataset.offline;
    const pendenteId = new URLSearchParams(location.search).get("pendente");
    const botao = form.querySelector('[type="submit"]');

    if (tipo === "familia") await incluirAssentamentosPendentes(form);

    if (pendenteId) {
      const item = await fila.obter(pendenteId);
      if (item) {
        preencher(form, item.dados);
        if (item.erros) mostrarErros(form, item.erros);
        avisar("Você está corrigindo um cadastro que ainda não foi enviado.", "info");
      }
    }

    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const dados = lerFormulario(form);
      const item = {
        id: pendenteId || form.dataset.uuid || novoUuid(),
        tipo,
        dados,
        titulo: tituloDoItem(tipo, dados),
        urlEdicao: location.pathname,
        criadoEm: new Date().toISOString(),
        estado: "pendente",
        erros: null,
      };

      botao.disabled = true;
      botao.setAttribute("aria-busy", "true");
      limparErros(form);
      const r = navigator.onLine ? await enviar(item) : { ok: false, motivo: "rede" };
      botao.disabled = false;
      botao.removeAttribute("aria-busy");

      if (r.ok) {
        if (pendenteId) await fila.remover(pendenteId);
        avisarNaProximaPagina(tipo === "assentamento" ? "✅ Assentamento salvo." : "✅ Família salva.");
        location.assign(r.url);
        return;
      }
      if (r.motivo === "validacao") {
        mostrarErros(form, r.erros);
        if (pendenteId) await fila.salvar({ ...item, estado: "erro", erros: r.erros });
        return;
      }
      // Sem conexão, sessão expirada ou falha do servidor: guarda no aparelho.
      await fila.salvar(item);
      await atualizarContador();
      const motivo = r.motivo === "sessao"
        ? "Sua sessão expirou. O cadastro foi guardado neste aparelho; entre novamente para enviá-lo."
        : "📴 Sem conexão. O cadastro foi guardado neste aparelho e será enviado quando a internet voltar.";
      if (pendenteId || form.dataset.uuid) {
        avisarNaProximaPagina(motivo, "info");
        location.assign(URL_PENDENCIAS);
        return;
      }
      // Cadastro novo: limpa o formulário para o próximo, mantendo o assentamento escolhido.
      const assentamento = form.elements.namedItem("assentamento")?.value;
      form.reset();
      form.dispatchEvent(new CustomEvent("cohapar:limpo"));
      if (assentamento) form.elements.namedItem("assentamento").value = assentamento;
      form.dispatchEvent(new CustomEvent("cohapar:preenchido", { bubbles: true }));
      avisar(motivo, "info");
    });
  }

  // ---------------------------------------------------------------- tela de pendências
  async function desenharPendencias() {
    const alvo = document.querySelector("[data-lista-pendencias]");
    if (!alvo) return;
    const itens = await fila.listar();
    alvo.replaceChildren();
    if (!itens.length) {
      const p = document.createElement("p");
      p.className = "vazio";
      p.textContent = "✅ Nenhum cadastro pendente neste aparelho.";
      alvo.append(p);
      return;
    }
    const ul = document.createElement("ul");
    ul.className = "lista-cartoes";
    for (const item of itens) {
      const li = document.createElement("li");
      li.className = "cartao" + (item.estado === "erro" ? " cartao--erro" : "");
      const h = document.createElement("h2");
      h.textContent = item.titulo;
      const estado = document.createElement("p");
      estado.textContent = (item.estado === "erro" ? "⚠️ Precisa de correção" : "⏳ Aguardando envio") +
        ` · salvo em ${new Date(item.criadoEm).toLocaleString("pt-BR")}`;
      li.append(h, estado);
      if (item.erros) {
        const lista = document.createElement("ul");
        for (const [campo, msgs] of Object.entries(item.erros)) {
          const e = document.createElement("li");
          e.textContent = `${campo === "__all__" ? "Geral" : campo}: ${msgs.join(" ")}`;
          lista.append(e);
        }
        li.append(lista);
      }
      const acoes = document.createElement("div");
      acoes.className = "acoes";
      const corrigir = document.createElement("a");
      corrigir.className = "botao";
      corrigir.href = `${item.urlEdicao}?pendente=${encodeURIComponent(item.id)}`;
      corrigir.textContent = "✏️ Revisar e corrigir";
      const descartar = document.createElement("button");
      descartar.type = "button";
      descartar.className = "botao botao--perigo";
      descartar.textContent = "🗑️ Descartar";
      descartar.addEventListener("click", async () => {
        if (!confirm(`Descartar “${item.titulo}”? Os dados deste cadastro serão perdidos.`)) return;
        await fila.remover(item.id);
        await atualizarContador();
        desenharPendencias();
      });
      acoes.append(corrigir, descartar);
      li.append(acoes);
      ul.append(li);
    }
    alvo.append(ul);
  }

  // ---------------------------------------------------------------- status e contador
  async function atualizarContador() {
    const total = (await fila.listar()).length;
    document.querySelectorAll("[data-contador-pendencias]").forEach((el) => {
      el.hidden = total === 0;
      el.textContent = total;
      el.setAttribute("aria-label", `${total} cadastro(s) não enviado(s)`);
    });
    return total;
  }

  function atualizarConexao() {
    const el = document.querySelector("[data-conexao]");
    if (!el) return;
    el.dataset.estado = navigator.onLine ? "online" : "offline";
    el.textContent = navigator.onLine
      ? "🟢 Conectado"
      : "📴 Sem conexão — os cadastros serão guardados neste aparelho";
  }

  async function aoVoltarConexao() {
    atualizarConexao();
    navigator.serviceWorker?.controller?.postMessage("atualizar");
    const r = await sincronizarFila();
    if (r && (r.enviados || r.comErro || r.interrompido)) avisar(`Conexão restabelecida: ${descreverResumo(r)}`, "info");
    desenharPendencias();
  }

  // ---------------------------------------------------------------- saída
  function prepararSaida() {
    const form = document.querySelector("form[data-sair]");
    form?.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const total = await atualizarContador();
      if (total && !confirm(
        `Há ${total} cadastro(s) ainda não enviado(s). Eles continuarão guardados neste aparelho ` +
        "e serão enviados no próximo acesso com internet. Deseja sair mesmo assim?")) return;
      // Remove as telas guardadas (que contêm dados de famílias) ao sair.
      if ("caches" in window) await caches.delete(CACHE_PAGINAS);
      form.submit();
    });
  }

  // ---------------------------------------------------------------- início
  async function iniciar() {
    const aviso = sessionStorage.getItem(CHAVE_AVISO);
    if (aviso) {
      sessionStorage.removeItem(CHAVE_AVISO);
      const { texto, tipo } = JSON.parse(aviso);
      avisar(texto, tipo);
    }

    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch((e) =>
        console.warn("Service worker não registrado; o modo offline não estará disponível.", e));
    }

    atualizarConexao();
    window.addEventListener("online", aoVoltarConexao);
    window.addEventListener("offline", atualizarConexao);
    prepararSaida();

    for (const form of document.querySelectorAll("form[data-offline]")) await prepararFormulario(form);

    document.querySelector("[data-sincronizar-agora]")?.addEventListener("click", async () => {
      const status = document.querySelector("[data-sincronizacao-status]");
      status.textContent = "Enviando…";
      status.textContent = descreverResumo(await sincronizarFila());
      desenharPendencias();
    });

    await desenharPendencias();
    if (navigator.onLine && (await atualizarContador())) {
      const r = await sincronizarFila();
      if (r && (r.enviados || r.comErro)) { avisar(descreverResumo(r), "info"); desenharPendencias(); }
    }
  }

  iniciar();
})();
