/*
 * Mapas (Leaflet 1.9.4, servido localmente em static/vendor para funcionar offline).
 *
 * data-mapa-seletor  → formulário de assentamento: GPS, toque no mapa e campos lat/lng sincronizados.
 * data-mapa-ponto    → detalhe: um marcador fixo (data-lat, data-lng, data-titulo).
 * data-mapa-geral    → lista: todos os assentamentos com coordenadas (URL do JSON no atributo).
 *
 * As imagens do mapa (tiles) vêm do OpenStreetMap e ficam guardadas pelo service
 * worker conforme são vistas. Sem internet, áreas não visitadas aparecem em branco,
 * mas o GPS e o registro de coordenadas continuam funcionando.
 */
(() => {
  "use strict";
  if (!window.L) return;

  const CENTRO_PARANA = [-24.7, -51.6];
  const ZOOM_ESTADO = 7;
  const ZOOM_LOCAL = 17;

  function criarMapa(el, centro = CENTRO_PARANA, zoom = ZOOM_ESTADO) {
    const mapa = L.map(el).setView(centro, zoom);
    const camada = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      crossOrigin: true, // permite ao service worker guardar as imagens sem custo excessivo de armazenamento
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(mapa);
    let avisou = false;
    camada.on("tileerror", () => {
      if (avisou) return;
      avisou = true;
      const nota = document.createElement("p");
      nota.className = "campo__ajuda";
      nota.textContent = "ℹ️ Parte do mapa não está disponível sem internet. As coordenadas continuam sendo registradas normalmente.";
      el.after(nota);
    });
    return mapa;
  }

  const arred = (n) => Math.round(n * 1e6) / 1e6;

  function iniciarSeletor(el) {
    const form = el.closest("form");
    const lat = form.elements.namedItem("latitude");
    const lng = form.elements.namedItem("longitude");
    const status = form.querySelector("[data-gps-status]");
    const mapa = criarMapa(el);
    let marcador = null;

    function posicionar(la, lo, centralizar = true) {
      if (marcador) marcador.setLatLng([la, lo]);
      else {
        marcador = L.marker([la, lo], { draggable: true, keyboard: true, title: "Local do assentamento" }).addTo(mapa);
        marcador.on("dragend", () => {
          const p = marcador.getLatLng();
          lat.value = arred(p.lat);
          lng.value = arred(p.lng);
        });
      }
      if (centralizar) mapa.setView([la, lo], Math.max(mapa.getZoom(), ZOOM_LOCAL - 2));
    }

    function lerCampos() {
      const la = parseFloat(lat.value), lo = parseFloat(lng.value);
      if (Number.isFinite(la) && Number.isFinite(lo) && Math.abs(la) <= 90 && Math.abs(lo) <= 180) posicionar(la, lo);
      else if (marcador) { marcador.remove(); marcador = null; }
    }

    mapa.on("click", (ev) => {
      lat.value = arred(ev.latlng.lat);
      lng.value = arred(ev.latlng.lng);
      posicionar(ev.latlng.lat, ev.latlng.lng, false);
    });
    lat.addEventListener("change", lerCampos);
    lng.addEventListener("change", lerCampos);
    form.addEventListener("cohapar:preenchido", lerCampos);
    lerCampos();

    form.querySelector("[data-usar-gps]")?.addEventListener("click", () => {
      if (!("geolocation" in navigator)) {
        status.textContent = "⚠️ Este aparelho não oferece localização por GPS. Marque o ponto no mapa ou digite as coordenadas.";
        return;
      }
      status.textContent = "📡 Obtendo localização… (ao ar livre a precisão é maior)";
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          const { latitude, longitude, accuracy } = pos.coords;
          lat.value = arred(latitude);
          lng.value = arred(longitude);
          posicionar(latitude, longitude);
          mapa.setView([latitude, longitude], ZOOM_LOCAL);
          status.textContent = `✅ Localização obtida (precisão aproximada de ${Math.round(accuracy)} m). Ajuste arrastando o marcador, se necessário.`;
        },
        (erro) => {
          const motivos = {
            1: "a permissão de localização foi negada. Libere o acesso à localização nas configurações do navegador",
            2: "o sinal de GPS não foi encontrado. Tente em local aberto",
            3: "o GPS demorou demais para responder. Tente novamente",
          };
          status.textContent = `⚠️ Não foi possível obter a localização: ${motivos[erro.code] || "erro desconhecido"}.`;
        },
        { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 },
      );
    });
  }

  function iniciarPonto(el) {
    const la = parseFloat(el.dataset.lat), lo = parseFloat(el.dataset.lng);
    const mapa = criarMapa(el, [la, lo], ZOOM_LOCAL - 1);
    L.marker([la, lo], { title: el.dataset.titulo }).addTo(mapa);
  }

  async function iniciarGeral(el) {
    const mapa = criarMapa(el);
    try {
      const resp = await fetch(el.dataset.mapaGeral, { credentials: "same-origin" });
      const { pontos } = await resp.json();
      if (!pontos.length) return;
      const limites = [];
      for (const p of pontos) {
        // Conteúdo do popup montado com textContent para não interpretar HTML vindo dos dados.
        const caixa = document.createElement("div");
        const link = document.createElement("a");
        link.href = p.url;
        link.textContent = p.nome;
        const mun = document.createElement("div");
        mun.textContent = p.municipio;
        caixa.append(link, mun);
        L.marker([p.lat, p.lng], { title: p.nome }).bindPopup(caixa).addTo(mapa);
        limites.push([p.lat, p.lng]);
      }
      mapa.fitBounds(limites, { padding: [30, 30], maxZoom: 15 });
    } catch {
      /* sem conexão e sem cópia guardada: o mapa fica só com o fundo */
    }
  }

  document.querySelectorAll("[data-mapa-seletor]").forEach(iniciarSeletor);
  document.querySelectorAll("[data-mapa-ponto]").forEach(iniciarPonto);
  document.querySelectorAll("[data-mapa-geral]").forEach(iniciarGeral);
})();
