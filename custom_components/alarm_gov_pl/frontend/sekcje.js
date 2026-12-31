// Lista po lewej, wybrana sekcja po prawej, oraz wygląd przycisku Pomocy. Na wąskim ekranie rozwija się pod nazwą.
// Ten sam plik jest w integracjach „Ostrzeżenia dla Polski”, „Mesh Radio Chat + Bot” i „Strażnik sieci dla UniFi”.
export const SECTIONS_CSS = `
.help-button{flex:none;margin-left:auto;min-height:36px;font:inherit;font-size:14px;color:inherit;background:none;border:1px solid currentColor;border-radius:18px;padding:6px 14px;cursor:pointer}
.secs{display:grid;grid-template-columns:minmax(260px,320px) minmax(0,1fr);gap:4px 0;align-items:start}
.secs-back,.secs>.in{background:var(--ha-card-background,var(--card-background-color));border:1px solid var(--ha-card-border-color,var(--divider-color));border-radius:var(--ha-card-border-radius,12px)}
.secs-back{grid-column:1;align-self:stretch;margin:0 16px 0 0}
.secs>button,.secs>.secs-foot{grid-column:1;grid-row:var(--n);margin:0 24px 0 8px;z-index:1}.secs>button.first{margin-top:8px}.secs>button.end{margin-bottom:8px}
.secs>button{display:flex;align-items:center;gap:10px;min-height:56px;padding:8px 10px;font:inherit;font-size:15px;text-align:left;color:inherit;background:color-mix(in srgb,var(--primary-text-color) 6%,transparent);border:1px solid transparent;border-radius:10px;cursor:pointer}
.secs>button:hover{background:color-mix(in srgb,var(--primary-text-color) 12%,transparent)}
.secs>button.on{background:color-mix(in srgb,var(--primary-color) 20%,transparent);border-color:var(--primary-color)}
.secs>button>span{flex:1;min-width:0;overflow-wrap:anywhere}.secs>button small{display:block;font-size:13px;color:var(--secondary-text-color)}
.secs i{flex:none;width:10px;height:10px;border-radius:50%;background:transparent}.secs i.ok{background:#43a047}.secs i.warn{background:#fb8c00}.secs i.bad{background:#e53935}
.secs.plain>button>i{display:none}
.secs>button svg{flex:none;width:18px;height:18px;fill:none;stroke:var(--secondary-text-color);stroke-width:2;stroke-linecap:round;stroke-linejoin:round;transform:rotate(-90deg)}
.secs>.in{display:none;grid-column:2;grid-row:1/-1;padding:16px}.secs>.in.on{display:block}
.secs .card{background:none;border:0;border-radius:0;padding:0}
.secs>.in>.card+.card{margin-top:12px}.secs .in>.card:not(:only-child){border:1px solid var(--divider-color);border-radius:12px;padding:14px}.secs .in>.card.do{background:var(--secondary-background-color)}
.secs>.secs-head{grid-column:1;grid-row:var(--n);z-index:1;margin:14px 24px 2px 18px;font-size:13px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:color-mix(in srgb,var(--primary-color) 70%,var(--primary-text-color))}.secs.tight>.secs-head{margin:12px 8px 6px}
.secs-foot{border-top:1px solid var(--divider-color);padding:12px 2px 14px;margin-top:8px!important}
.secs.tight{display:block;padding:6px;background:var(--ha-card-background,var(--card-background-color));border:1px solid var(--ha-card-border-color,var(--divider-color));border-radius:var(--ha-card-border-radius,12px)}
.secs.tight>.secs-back{display:none}.secs.tight>button{width:100%;margin:0 0 4px;scroll-margin-top:var(--secs-top,12px)}
.secs.tight>button svg{transform:none}.secs.tight>button[aria-expanded=true] svg{transform:rotate(180deg)}
.secs.tight>button.auto{background:color-mix(in srgb,var(--primary-text-color) 6%,transparent);border-color:transparent}.secs.tight>.in.auto{display:none}
.secs.tight>.in{background:none;border:0;border-left:3px solid var(--primary-color);border-radius:0;padding:4px 6px 12px 12px;margin:2px 0 10px 6px}
.secs.tight>.secs-foot{margin:4px 6px 0!important}`;

const node = (tag, props = {}, ...children) => {
  const made = Object.assign(document.createElement(tag), props);
  made.append(...children);
  return made;
};

// items = [{ id, name, body: [węzły], group: tytuł grupy albo nic }], foot = to, co ma być zawsze widoczne pod listą.
// open i onopen: pamięć otwartej sekcji dla strony, która buduje się od nowa
export const sections = (items, { foot = [], open: first = "", onopen } = {}) => {
  const root = node("div", { className: "secs plain" }), parts = {};
  let open = first, tight = false;
  const shown = () => items.map(({ id }) => id).filter((id) => !parts[id].button.hidden);
  const heads = {}; // tytuł grupy: nagłówek nad jej pierwszym działem
  const draw = () => {
    // Na szerokim ekranie zawsze coś widać. „auto” = nikt tego nie wybrał, więc na wąskim zostaje zwinięte
    const visible = shown(), auto = !visible.includes(open), now = auto ? visible[0] : open;
    const lines = {}, groups = new Set();
    let line = 0;
    for (const { id, group } of items.filter((item) => visible.includes(item.id))) {
      if (group && !groups.has(group)) { groups.add(group); heads[group].style.setProperty("--n", line += 1); }
      lines[id] = line += 1;
    }
    for (const [group, head] of Object.entries(heads)) head.hidden = !groups.has(group);
    for (const { id } of items) {
      const { button, body } = parts[id], on = id === now;
      for (const part of [button, body]) { part.classList.toggle("on", on); part.classList.toggle("auto", on && auto); }
      button.setAttribute("aria-expanded", String(on && (!auto || !tight)));
      button.classList.toggle("first", id === visible[0] && !groups.size);
      button.classList.toggle("end", !foot.length && id === visible.at(-1));
      button.style.setProperty("--n", lines[id] || 0);
    }
    root.style.gridTemplateRows = `repeat(${line + 1},auto) 1fr`;
    back.style.gridRow = `1/${line + 2}`;
    bottom.style.setProperty("--n", line + 1);
  };
  const show = (id) => {
    open = tight && open === id ? "" : id;
    draw();
    onopen?.(open);
    // Zwinięta wyżej sekcja przesuwa stronę, więc wybrana nazwa mogła uciec z ekranu
    if (open && tight) requestAnimationFrame(() => parts[id].button.scrollIntoView({ block: "start" }));
  };
  const back = node("div", { className: "secs-back" }), bottom = node("div", { className: "secs-foot" }, ...foot);
  for (const { id, name, body, group } of items) {
    if (group && !heads[group]) heads[group] = node("div", { className: "secs-head", textContent: group });
    const button = node("button", { type: "button" }), dot = node("i"), text = node("small");
    const label = node("span", {}, name, text), arrow = node("span");
    arrow.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>';
    button.append(dot, label, arrow.firstChild);
    button.addEventListener("click", () => show(id));
    parts[id] = { button, dot, text, body: node("div", { className: "in" }, ...body) };
  }
  const begun = new Set(), above = ({ group }) => (group && !begun.has(group) ? (begun.add(group), [heads[group]]) : []);
  root.append(back, ...items.flatMap((item) => [...above(item), parts[item.id].button, parts[item.id].body]), ...(foot.length ? [bottom] : []));
  // Liczy się miejsce na sekcje, a nie szerokość okna, bo obok bywa menu boczne
  new ResizeObserver(([entry]) => {
    const now = entry.contentRect.width < 720;
    if (!entry.contentRect.width || now === tight) return;
    root.classList.toggle("tight", tight = now);
    draw();
  }).observe(root);
  draw();
  return {
    root,
    show,
    // kind: ok, warn, bad albo pusty, gdy kropka nic by nie mówiła
    status(id, text, kind = "") {
      parts[id].text.textContent = text;
      parts[id].dot.className = kind;
      root.classList.toggle("plain", items.every((item) => !parts[item.id].dot.className));
    },
    hide(id, hidden) {
      if (parts[id].button.hidden === hidden) return;
      parts[id].button.hidden = parts[id].body.hidden = hidden;
      draw();
    },
  };
};
