// Language switch and the clickable example. Dutch lives in index.html; text.js holds English and French.
{
  const $ = (id) => document.getElementById(id);
  const slots = [...document.querySelectorAll("[data-t]")];
  const numbers = [...document.querySelectorAll("[data-n]")];
  const copyButtons = document.querySelectorAll(".code button");
  const dutch = Object.fromEntries(slots.map((e) => [e.dataset.t, e.innerHTML]));
  const dutchNumbers = numbers.map((e) => e.textContent);
  const COLORS = { rephrase: "#2563eb", assumption: "#d97706", derivation: "#6b7280", check: "#059669",
    correction: "#dc2626", tangent: "#7c3aed", conclusion: "#15803d" };
  const TYPES = ["rephrase", "derivation", "derivation", "conclusion", "correction", "conclusion"];
  const CX = 240, CY = 220, W = 146, H = 58;
  const spots = TYPES.map((_, i) => {
    const a = ((i * 60 - 90) * Math.PI) / 180;
    return { x: CX + Math.cos(a) * 186, y: CY + Math.sin(a) * 184 };
  });
  let lang = "nl";
  let step = 2;

  // Point where the line from a node's centre towards (tx, ty) leaves its box.
  const edgePoint = (p, tx, ty, gap) => {
    const dx = tx - p.x, dy = ty - p.y;
    const k = Math.min((W / 2 + gap) / Math.abs(dx || 1e-6), (H / 2 + gap) / Math.abs(dy || 1e-6));
    return [p.x + dx * k, p.y + dy * k];
  };
  const arrow = (i) => {
    const a = spots[i], b = spots[i + 1];
    const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
    const cx = mx + (mx - CX) * 0.12, cy = my + (my - CY) * 0.12;
    const [x1, y1] = edgePoint(a, cx, cy, 2), [x2, y2] = edgePoint(b, cx, cy, 5);
    const fix = TYPES[i + 1] === "correction";
    return `<path d="M${x1} ${y1}Q${cx} ${cy} ${x2} ${y2}" fill="none" stroke="${fix ? COLORS.correction : "var(--ink-2)"}"
      stroke-width="2.5" ${fix ? 'stroke-dasharray="6 5"' : ""} marker-end="url(#${fix ? "fix" : "tip"})"/>`;
  };
  const marker = (id, color) => `<marker id="${id}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5"
    markerHeight="5.5" orient="auto"><path d="M0 0 10 5 0 10z" fill="${color}"/></marker>`;

  function drawMap() {
    const t = TEXT[lang];
    $("map").setAttribute("aria-label", t.mapLabel);
    $("map").innerHTML = `<defs>${marker("tip", "var(--ink-2)")}${marker("fix", COLORS.correction)}</defs>
      ${TYPES.slice(1).map((_, i) => arrow(i)).join("")}
      <circle cx="${CX}" cy="${CY}" r="62" fill="var(--brand)"/>
      <text text-anchor="middle" fill="#fff" font-family="system-ui" font-size="16">${t.centre
        .map((l, i) => `<tspan x="${CX}" y="${CY - 15 + i * 21}" ${i ? "" : 'font-weight="700"'}>${l}</tspan>`).join("")}</text>
      ${TYPES.map((type, i) => {
        const { x, y } = spots[i], s = t.steps[i], c = COLORS[type];
        return `<g class="node" role="button" tabindex="0" data-i="${i}" aria-label="${i + 1}. ${t.types[type]}. ${s.text}">
          <rect x="${x - W / 2}" y="${y - H / 2}" width="${W}" height="${H}" rx="11" stroke="${c}"
            style="fill:color-mix(in srgb,${c} 16%,var(--surface))"/>
          <text x="${x}" y="${y - 5}">${i + 1}. ${t.types[type]}</text><text class="v" x="${x}" y="${y + 17}">${s.short}</text>
          ${s.flag ? `<circle cx="${x + W / 2 - 4}" cy="${y - H / 2 + 3}" r="11" fill="#f5b83d"/><text x="${x + W / 2 - 4}" y="${y - H / 2 + 9}" style="fill:#3b2300;font-weight:800">!</text>` : ""}</g>`;
      }).join("")}`;
    showStep();
  }

  function showStep() {
    const t = TEXT[lang], s = t.steps[step];
    for (const n of document.querySelectorAll(".node")) n.setAttribute("aria-pressed", String(+n.dataset.i === step));
    $("it").textContent = `${t.step} ${step + 1}/6: ${t.types[TYPES[step]]}`;
    $("ix").textContent = s.text;
    $("if").hidden = !s.flag;
    $("if").textContent = s.flag || "";
    $("prev").setAttribute("aria-label", t.prev);
    $("next").setAttribute("aria-label", t.next);
  }

  // € 25,374 in Dutch, €25.374 in English, 25,374 € in French.
  const localNumber = (s) =>
    lang === "en" ? s.replace(/(\d),(\d)/g, "$1.$2").replace("€ ", "€")
    : lang === "fr" ? s.replace(/^€ (.+)$/, "$1 €") : s;

  function setLang(next) {
    lang = next;
    const t = TEXT[lang];
    document.documentElement.lang = lang;
    for (const e of slots) e.innerHTML = lang === "nl" ? dutch[e.dataset.t] : (t.page[e.dataset.t] ?? dutch[e.dataset.t]);
    numbers.forEach((e, i) => (e.textContent = localNumber(dutchNumbers[i])));
    $("work").src = `img/work-${lang}.webp`;
    for (const a of document.querySelectorAll('a[href^="demo.html"]')) a.href = `demo.html?lang=${lang}`;
    $("work").alt = t.workAlt;
    $("insideimg").alt = t.insideAlt;
    $("types").innerHTML = Object.keys(COLORS).map((k) => `<li><i style="--c:${COLORS[k]}"></i>${t.types[k]}</li>`).join("");
    $("menu").querySelector("div").innerHTML = $("links").innerHTML;
    for (const b of $("lang").children) b.setAttribute("aria-pressed", String(b.dataset.l === lang));
    for (const b of copyButtons) b.textContent = t.copy;
    drawMap();
  }

  const go = (i) => { step = (i + 6) % 6; showStep(); };
  $("map").addEventListener("click", (e) => { const n = e.target.closest(".node"); if (n) go(+n.dataset.i); });
  $("map").addEventListener("keydown", (e) => {
    const n = e.target.closest(".node");
    if (n && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); go(+n.dataset.i); }
  });
  $("prev").addEventListener("click", () => go(step - 1));
  $("next").addEventListener("click", () => go(step + 1));
  for (const b of copyButtons) b.addEventListener("click", async () => {
    const code = b.nextElementSibling;
    try { await navigator.clipboard.writeText(code.textContent); b.textContent = TEXT[lang].copied; }
    catch { getSelection().selectAllChildren(code); } // clipboard blocked: select it for the visitor
  });
  $("menu").addEventListener("click", (e) => { if (e.target.closest("a")) $("menu").open = false; });
  $("lang").addEventListener("click", (e) => {
    const l = e.target.dataset.l;
    if (!l) return;
    setLang(l);
    try { localStorage.setItem("mapme-site-lang", l); } catch { /* storage may be blocked */ }
  });

  let saved = null;
  try { saved = localStorage.getItem("mapme-site-lang"); } catch { /* storage may be blocked */ }
  const wanted = [new URLSearchParams(location.search).get("lang"), saved, navigator.language?.slice(0, 2)];
  setLang(wanted.find((l) => l && Object.hasOwn(TEXT, l)) ?? "nl");
}
