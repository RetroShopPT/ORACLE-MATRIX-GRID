// Local presentation controls. No message reads, network, or external fonts.
(() => {
  const root = document.documentElement;
  const settings = [
    ['fx', 'FX', 'Movimento das estrelas e barras', true],
    ['crt', 'CRT', 'Linhas de varrimento', false]
  ];
  const panel = document.createElement('div');
  panel.id = 'oracle-fx';
  panel.setAttribute('role', 'group');
  panel.setAttribute('aria-label', 'Efeitos visuais do Oracle');
  const brand = document.createElement('span');
  brand.className = 'wordmark';
  brand.setAttribute('role','img');
  brand.setAttribute('aria-label','Oracle');
  panel.append(brand);
  for (const [id,label,description,initial] of settings) {
    const key = 'oracle.bbs.' + id;
    const attr = 'data-oracle-' + id;
    const button = document.createElement('button');
    button.type = 'button';
    button.title = description;
    button.textContent = label;
    button.setAttribute('aria-label', description);
    function apply(value) {
      root.toggleAttribute(attr, value);
      button.setAttribute('aria-pressed', String(value));
    }
    let enabled = initial;
    try {
      const value = localStorage.getItem(key);
      if (value !== null) enabled = value === '1';
    } catch {}
    apply(enabled);
    button.addEventListener('click', () => {
      const next = !root.hasAttribute(attr);
      apply(next);
      try { localStorage.setItem(key, next ? '1' : '0'); } catch {}
    });
    panel.append(button);
  }
  function attach() {
    if (panel.isConnected) return;
    const sidebar = document.getElementById('sidebar');
    if (sidebar) sidebar.prepend(panel);
  }
  attach();
  new MutationObserver(attach).observe(document.body, {subtree:true, childList:true});
})();