// Mali zamjenski "dash" sloj: učita podatke, izračuna skupove i iscrta dijelove stranice.
window.dash = (() => {
  const loaders = {}, calcs = {}, draws = {}, data = {};
  let ready = false, failed = false;
  const rows = (r) => Array.isArray(r) ? r : (r && r.rows) || [];
  const run = (name) => {
    const fn = draws[name];
    if (!fn) return;
    for (const e of document.querySelectorAll('[data-draw="' + name + '"]')) {
      try { fn(e); } catch (err) { console.error('draw', name, err); }
    }
  };
  return {
    colors: ['#2a6fdb', '#e8590c', '#2f8f4e', '#9c36b5', '#c92a2a', '#0b7285'],
    loader: (id, o) => { loaders[id] = o; },
    calc: (id, o) => { calcs[id] = o; },
    data: (id) => ready && id in data ? {status: 'ok', data: data[id]} : {status: failed ? 'error' : 'loading', data: null},
    draw: (name, fn) => { if (fn) { draws[name] = fn; if (ready) run(name); } else run(name); },
    setLink: () => {},
    __fail: () => { failed = true; for (const n in draws) run(n); },
    __start: (src) => {
      for (const id in loaders) {
        try { data[id] = rows(loaders[id].fn({answer: src[id]})); } catch (e) { console.error('loader', id, e); }
      }
      let left = Object.keys(calcs), guard = 0;
      while (left.length && guard++ < 50) {
        left = left.filter((id) => {
          const c = calcs[id];
          if (!c.inputs.every((i) => i in data)) return true;
          try { data[id] = rows(c.fn(...c.inputs.map((i) => data[i]))); } catch (e) { console.error('calc', id, e); data[id] = []; }
          return false;
        });
      }
      ready = true;
      for (const n in draws) run(n);
    }
  };
})();
