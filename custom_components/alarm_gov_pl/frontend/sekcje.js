// Lista po lewej, wybrana sekcja po prawej, oraz wygląd przycisku Pomocy. Na wąskim ekranie rozwija się pod nazwą.
// Ten sam plik jest w integracjach „Ostrzeżenia dla Polski”, „Mesh Radio Chat + Bot” i „Strażnik sieci dla UniFi”.
export const SECTIONS_CSS = `
.help-button{flex:none;margin-left:auto;min-height:36px;font:inherit;font-size:14px;color:inherit;background:none;border:1px solid currentColor;border-radius:18px;padding:6px 14px;cursor:pointer}
/* Lista i treść są w jednej ramce. Strona, która ma własną, wyłącza tę przez --secs-edge, --secs-face i --secs-round */
.secs{display:grid;grid-template-columns:minmax(260px,320px) minmax(0,1fr);gap:4px 0;align-items:start;background:var(--secs-face,var(--ha-card-background,var(--card-background-color)));border:var(--secs-edge,1px solid var(--ha-card-border-color,var(--divider-color)));border-radius:var(--secs-round,var(--ha-card-border-radius,12px))}
.secs-back{grid-column:1;align-self:stretch;margin:8px 0;border-right:1px solid var(--divider-color)}
.secs>button,.secs>.secs-foot{grid-column:1;grid-row:var(--n);margin:0 12px 0 8px;z-index:1}.secs>button.first{margin-top:8px}.secs>button.end{margin-bottom:8px}
.secs>button{display:flex;align-items:center;gap:10px;min-height:56px;padding:8px 10px;font:inherit;font-size:15px;text-align:left;color:inherit;background:color-mix(in srgb,var(--primary-text-color) 6%,transparent);border:1px solid transparent;border-radius:10px;cursor:pointer}
.secs>button:hover{background:color-mix(in srgb,var(--primary-text-color) 12%,transparent)}
.secs>button.on{background:color-mix(in srgb,var(--primary-color) 20%,transparent);border-color:var(--primary-color)}
.secs>button>span{flex:1;min-width:0;overflow-wrap:anywhere}.secs>button small{display:block;font-size:13px;color:var(--secondary-text-color)}
.secs i{flex:none;width:10px;height:10px;border-radius:50%;background:transparent}.secs i.ok{background:#43a047}.secs i.warn{background:#fb8c00}.secs i.bad{background:#e53935}
.secs.plain>button>i{display:none}
.secs>button svg{flex:none;width:18px;height:18px;fill:none;stroke:var(--secondary-text-color);stroke-width:2;stroke-linecap:round;stroke-linejoin:round;transform:rotate(-90deg)}
.secs>.in{display:none;grid-column:2;grid-row:1/-1;padding:16px}.secs>.in.on{display:block}
.secs .card{background:none;border:0;border-radius:0;padding:0}
.secs>.in>.card+.card{margin-top:12px}.secs .in>.card:not(:only-child):not(.askrow+:last-child){border:1px solid var(--divider-color);border-radius:12px;padding:14px}.secs .in>.card.do{background:var(--secondary-background-color)}
.secs>.secs-head{grid-column:1;grid-row:var(--n);z-index:1;margin:14px 12px 2px 18px;font-size:13px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:color-mix(in srgb,var(--primary-color) 70%,var(--primary-text-color))}.secs.tight>.secs-head{margin:12px 8px 6px}
.secs-foot{border-top:1px solid var(--divider-color);padding:12px 2px 14px;margin-top:8px!important}
.secs.tight{display:block;padding:6px}
.secs.tight>.secs-back{display:none}.secs.tight>button{width:100%;margin:0 0 4px;scroll-margin-top:var(--secs-top,12px)}
.secs.tight>button svg{transform:none}.secs.tight>button[aria-expanded=true] svg{transform:rotate(180deg)}
.secs.tight>button.auto{background:color-mix(in srgb,var(--primary-text-color) 6%,transparent);border-color:transparent}.secs.tight>.in.auto{display:none}
.secs.tight>.in{border-left:3px solid var(--primary-color);padding:4px 6px 12px 12px;margin:2px 0 10px 6px}
.secs.tight>.secs-foot{margin:4px 6px 0!important}
/* Czyje to jest, np. nazwa węzła: mały napis nad tytułem działu. Strona ustawia --secs-where i --secs-drop */
.secs>.in.on::before{content:var(--secs-where);display:block;height:22px;font-size:13px;line-height:18px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:color-mix(in srgb,var(--primary-color) 70%,var(--primary-text-color))}
/* Krótka treść zostaje na ekranie, gdy długa lista po lewej jest przewinięta */
.secs:not(.tight)>.in{position:sticky;top:0;align-self:start}
/* „?” z opisem działu: w rogu, przy tytule karty. Dział bez tytułu dostaje własny wiersz */
.secs.tight>.in{position:relative}.secs .askrow{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:0 2px 10px}.secs .askrow b{font-size:20px;font-weight:700;line-height:1.3}.secs.tight .askrow b{visibility:hidden}
.secs>.in:has(h2,[data-titled])>.askrow{position:absolute;top:calc(12px + var(--secs-drop,0px));right:14px;padding:0;z-index:1}.secs>.in:has(>.card~.card)>.askrow{top:calc(23px + var(--secs-drop,0px))!important;right:27px!important}.secs>.in:has(h2,[data-titled])>.askrow b{display:none}.secs>.in:has(>.askrow) h2{padding-right:56px!important}.secs>.in:has(>[data-framed])>.askrow{margin:5px 8px 0 0}
/* Tytuł z przyciskiem w jednym wierszu: miejsce na „?” zostawia cały wiersz */
.secs>.in:has(>.askrow) .row:has(>h2){padding-right:46px;min-height:44px}.secs>.in:has(>.askrow) .row>h2{padding-right:0!important}.secs>.in:has(.row>h2:first-child)>.askrow{margin-top:10px}
.secs .askhead{display:flex;align-items:center;gap:12px}.secs .askhead>:last-child{margin-left:auto}.secs .askhead>button:nth-last-child(2){margin-left:auto}.secs .askhead>button:nth-last-child(2)+button{margin-left:0}
.secs :is(.askrow,.askhead)>button:last-child{flex:none;width:32px;height:32px;padding:0;border:1.5px solid var(--primary-color);border-radius:50%;background:var(--ha-card-background,var(--card-background-color));font:inherit;font-size:15px;font-weight:700;color:color-mix(in srgb,var(--primary-color) 75%,var(--primary-text-color));cursor:pointer;position:relative}.secs :is(.askrow,.askhead)>button:last-child::after{content:"";position:absolute;inset:-8px}.secs :is(.askrow,.askhead)>button:last-child:hover{background:color-mix(in srgb,var(--primary-color) 18%,transparent)}
.secs.tight>.in:has(h2,[data-titled])>.askrow{top:calc(4px + var(--secs-drop,0px));right:10px}.secs.tight>.in:has(>.card~.card)>.askrow{top:calc(11px + var(--secs-drop,0px))!important;right:20px!important}`;

const node = (tag, props = {}, ...children) => {
  const made = Object.assign(document.createElement(tag), props);
  made.append(...children);
  return made;
};

// Element, który przewija stronę. Bywa poza cieniem, w którym stoją działy
const scroller = (from) => {
  for (let at = from; at; at = at.assignedSlot || at.parentNode || at.host) if (at instanceof Element && at.scrollHeight > at.clientHeight && /auto|scroll/.test(getComputedStyle(at).overflowY)) return at;
  return null;
};

// items = [{ id, name, body: [węzły], group: tytuł grupy albo nic, word: hasło Pomocy, gdy inne niż klucz i id }], foot = to, co ma być zawsze widoczne pod listą.
// ask = { help: obietnica z helper() z podrecznik.js, key: początek nazw haseł, name: opis przycisku }: „?” przy działach, które mają hasło
// guard(id): czy wolno przejść do innego działu, np. gdy w otwartym jest coś niezapisanego
// open i onopen: pamięć otwartej sekcji dla strony, która buduje się od nowa
export const sections = (items, { foot = [], open: first = "", onopen, ask, guard } = {}) => {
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
    if (id !== open && guard && !guard(id)) return;
    open = tight && open === id ? "" : id;
    draw();
    onopen?.(open);
    // Długi dział wybrany z dołu listy zaczyna się od początku, a nie od środka
    if (!tight && open) requestAnimationFrame(() => {
      const { body } = parts[open] || {}, view = body && scroller(root);
      if (view && body.getBoundingClientRect().top < view.getBoundingClientRect().top - 1) view.scrollTop += body.getBoundingClientRect().top - view.getBoundingClientRect().top - 8;
    });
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
  if (ask) Promise.resolve(ask.help).then(async (help) => {
    await help?.ready;
    for (const { id, name, word = `${ask.key}.${id}` } of items) {
      if (!help?.has(word)) continue;
      const button = node("button", { type: "button", textContent: "?", title: `${ask.name}: ${name}`, onclick: () => help.open(word, root.getRootNode()) });
      button.setAttribute("aria-label", `${ask.name}: ${name}`);
      // Pierwszy podtytuł bywa taki sam jak nazwa działu. Wtedy „?” stoi przy nim, bez drugiego napisu
      const { body } = parts[id], head = body.querySelector("h2") ? null : body.querySelector("h3");
      if (head?.textContent.startsWith(name)) { head.classList.add("askhead"); head.append(button); } else body.prepend(node("div", { className: "askrow" }, node("b", {}, name), button));
    }
  }).catch(() => {});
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
