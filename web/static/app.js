/* D4 DPS Calculator client behaviors:
 *   1. Dynamic row management (affix / global tables)
 *   2. localStorage auto-save / restore
 *   3. Class change → auto-fill main stat label + Base Life default
 */
(function () {
  const STORAGE_KEY = 'd4-dps-form-v1';

  function bindRowRemoval(scope) {
    scope.querySelectorAll('.btn-remove').forEach((btn) => {
      if (btn.dataset.bound) return;
      btn.dataset.bound = '1';
      btn.addEventListener('click', (e) => {
        const tr = e.target.closest('tr');
        if (tr) {
          tr.remove();
          updateCount();
          saveForm();
        }
      });
    });
  }

  function setupDynamicRows(name) {
    const tpl = document.getElementById(name + '-row-template');
    const tbody = document.getElementById(name + '-tbody');
    const addBtn = document.getElementById('add-' + name + '-btn');
    if (!tpl || !tbody || !addBtn) return;
    addBtn.addEventListener('click', () => {
      const node = tpl.content.firstElementChild.cloneNode(true);
      tbody.appendChild(node);
      bindRowRemoval(node.parentElement);
      updateCount();
    });
  }

  function updateCount() {
    document.querySelectorAll('[data-count]').forEach((el) => {
      const name = el.dataset.count;
      const tbody = document.getElementById(name + '-tbody');
      const filled = tbody
        ? Array.from(tbody.querySelectorAll('tr')).filter((r) => {
            const labelInput = r.querySelector('input[type="text"]');
            return labelInput && labelInput.value.trim();
          }).length
        : 0;
      el.textContent = '(' + filled + ')';
    });
  }

  function setupClassAutoFill() {
    const form = document.getElementById('dps-form');
    const meta = JSON.parse(form.dataset.classMeta || '{}');
    const sel = document.getElementById('class-select');
    const mainStatLabel = document.getElementById('main-stat-label');
    const baseLifeInput = document.getElementById('base-life');
    const maxLifeInput = document.getElementById('max-life');
    if (!sel) return;

    function apply(key, { force = false } = {}) {
      const m = meta[key];
      if (!m) return;
      if (mainStatLabel) mainStatLabel.textContent = m.main_stat;
      if (baseLifeInput && (force || baseLifeInput.value === '' || baseLifeInput.value === '0')) {
        baseLifeInput.value = m.base_life;
        if (maxLifeInput && (maxLifeInput.value === '' || maxLifeInput.value === '0')) {
          maxLifeInput.value = m.base_life;
        }
      }
    }

    apply(sel.value, { force: false });
    sel.addEventListener('change', () => apply(sel.value, { force: true }));
  }

  /* localStorage: serialize all named inputs (single + arrays) */
  function serializeForm() {
    const form = document.getElementById('dps-form');
    if (!form) return null;
    const data = { single: {}, arrays: {} };
    Array.from(form.elements).forEach((el) => {
      if (!el.name) return;
      const isArr = el.name.endsWith('[]');
      const key = isArr ? el.name.slice(0, -2) : el.name;
      let v;
      if (el.type === 'checkbox') v = el.checked ? '1' : '';
      else v = el.value;
      if (isArr) {
        (data.arrays[key] = data.arrays[key] || []).push(v);
      } else {
        data.single[key] = v;
      }
    });
    return data;
  }

  function saveForm() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(serializeForm())); } catch (_) {}
  }

  function ensureRowCount(name, n) {
    const tbody = document.getElementById(name + '-tbody');
    const tpl = document.getElementById(name + '-row-template');
    if (!tbody || !tpl) return;
    while (tbody.children.length < n) {
      const node = tpl.content.firstElementChild.cloneNode(true);
      tbody.appendChild(node);
    }
    while (tbody.children.length > n && n > 0) {
      tbody.removeChild(tbody.lastElementChild);
    }
  }

  function isPlainObject(v) {
    return v !== null && typeof v === 'object' && !Array.isArray(v);
  }

  function restoreForm() {
    let raw;
    try { raw = localStorage.getItem(STORAGE_KEY); } catch (_) { return; }
    if (!raw) return;
    let data;
    try { data = JSON.parse(raw); } catch (_) { return; }
    if (!isPlainObject(data)) return;

    const arrays = isPlainObject(data.arrays) ? data.arrays : {};
    const single = isPlainObject(data.single) ? data.single : {};

    /* arrays first: ensure correct row count then set values */
    Object.entries(arrays).forEach(([key, values]) => {
      if (!Array.isArray(values)) return;
      const stem = key.startsWith('affix') ? 'affix' : key.startsWith('global') ? 'global' : null;
      if (stem) ensureRowCount(stem, Math.max(values.length, 3));
    });

    Object.entries(arrays).forEach(([key, values]) => {
      if (!Array.isArray(values)) return;
      const inputs = document.querySelectorAll(`[name="${key}[]"]`);
      values.forEach((v, i) => {
        const el = inputs[i];
        if (!el) return;
        if (el.type === 'checkbox') el.checked = !!v;
        else el.value = v;
      });
    });

    Object.entries(single).forEach(([key, v]) => {
      const el = document.querySelector(`[name="${key}"]`);
      if (!el) return;
      if (el.type === 'checkbox') el.checked = !!v;
      else el.value = v;
    });
  }

  function debounce(fn, ms) {
    let timer = null;
    return function () {
      clearTimeout(timer);
      timer = setTimeout(fn, ms);
    };
  }

  function setupAutoSave() {
    const form = document.getElementById('dps-form');
    if (!form) return;
    const save = debounce(saveForm, 150);
    form.addEventListener('input', save);
    form.addEventListener('change', save);
  }

  function setupD2CoreImport() {
    const btn = document.getElementById('import-d2core-btn');
    const urlInput = document.getElementById('d2core-url');
    const status = document.getElementById('import-status');
    const variantLabel = document.getElementById('variant-label');
    const variantSel = document.getElementById('d2core-variant');
    let currentUrl = '';

    if (!btn || !urlInput) return;

    function showVariants(names, activeIdx) {
      if (!variantLabel || !variantSel) return;
      if (!names || names.length <= 1) {
        variantLabel.style.display = 'none';
        return;
      }
      variantSel.innerHTML = names.map((n, i) =>
        '<option value="' + i + '"' + (i === activeIdx ? ' selected' : '') + '>' + n + '</option>'
      ).join('');
      variantLabel.style.display = '';
    }

    async function doImport(variantIdx) {
      const url = currentUrl;
      if (!url) return;
      btn.disabled = true;
      status.textContent = '加载中...';

      try {
        const resp = await fetch('/api/import-from-url', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ url, variant: variantIdx }),
        });
        const data = await resp.json();
        if (data.error) { status.textContent = '错误: ' + data.error; return; }

        fillFormFromIntermediate(data.intermediate);
        showVariants(data.variants, data.variant_index);
        const warns = data.warnings || [];
        const criticals = warns.filter(w => w.severity === 'critical');
        if (criticals.length) {
          status.textContent = '⚠️ ' + criticals.map(w => w.message).join('; ');
        } else {
          status.textContent = '✓ 已导入 ' + data.bd_id + ' (' + (warns.length || 0) + ' 条提示)';
        }
        saveForm();
      } catch (e) {
        status.textContent = '网络错误: ' + e.message;
      } finally {
        btn.disabled = false;
      }
    }

    btn.addEventListener('click', () => {
      currentUrl = urlInput.value.trim();
      if (!currentUrl) { status.textContent = '请输入 URL'; return; }
      doImport(0);
    });

    if (variantSel) {
      variantSel.addEventListener('change', () => {
        doImport(parseInt(variantSel.value, 10) || 0);
      });
    }
  }

  function fillFormFromIntermediate(d) {
    const classSel = document.getElementById('class-select');
    if (classSel) { classSel.value = d.class; classSel.dispatchEvent(new Event('change')); }

    const msInput = document.querySelector('[name="main_stat"]');
    if (msInput) msInput.value = d.main_stat;

    const wpMin = document.querySelector('[name="weapon_min"]');
    const wpMax = document.querySelector('[name="weapon_max"]');
    if (wpMin) wpMin.value = d.weapon.min;
    if (wpMax) wpMax.value = d.weapon.max;

    const skillName = document.querySelector('[name="skill_name"]');
    const skillPct = document.querySelector('[name="skill_percent"]');
    const skillHits = document.querySelector('[name="hits_per_second"]');
    const skillKind = document.querySelector('[name="skill_kind"]');
    if (skillName) skillName.value = d.skill.name;
    if (skillPct) skillPct.value = d.skill.percent;
    if (skillHits) skillHits.value = d.skill.hits_per_second;
    if (skillKind) skillKind.value = d.skill.kind;

    ensureRowCount('affix', Math.max(d.affixes.length, 3));
    d.affixes.forEach((a, i) => {
      const row = document.querySelectorAll('#affix-tbody tr')[i];
      if (!row) return;
      row.querySelector('[name="affix_label[]"]').value = a.label;
      row.querySelector('[name="affix_value[]"]').value = a.value;
      row.querySelector('[name="affix_condition[]"]').value = a.condition;
    });

    ensureRowCount('global', Math.max(d.globals.length, 3));
    d.globals.forEach((g, i) => {
      const row = document.querySelectorAll('#global-tbody tr')[i];
      if (!row) return;
      row.querySelector('[name="global_label[]"]').value = g.label;
      row.querySelector('[name="global_value[]"]').value = g.value;
      const cond = [
        g.requires_crit ? 'crit' : '',
        g.requires_vulnerable ? 'vuln' : '',
        g.requires_overpower ? 'op' : '',
      ].filter(Boolean).join('+');
      row.querySelector('[name="global_condition[]"]').value = cond;
    });

    const critEl = document.querySelector('[name="crit_chance"]');
    const vulnEl = document.querySelector('[name="vulnerable_uptime"]');
    const opEl = document.querySelector('[name="overpower_chance"]');
    const asEl = document.querySelector('[name="attack_speed_multiplier"]');
    if (critEl) critEl.value = d.crit_chance;
    if (vulnEl) vulnEl.value = d.vulnerable_uptime;
    if (opEl) opEl.value = d.overpower_chance;
    if (asEl) asEl.value = d.attack_speed_multiplier;

    if (d.overpower) {
      const opLifePct = document.querySelector('[name="op_current_life_pct"]');
      const opMaxLife = document.querySelector('[name="op_max_life"]');
      const opBaseLife = document.querySelector('[name="op_base_life"]');
      const opFortify = document.querySelector('[name="op_current_fortify"]');
      if (opLifePct) opLifePct.value = d.overpower.current_life_pct;
      if (opMaxLife) opMaxLife.value = d.overpower.max_life;
      if (opBaseLife) opBaseLife.value = d.overpower.base_life;
      if (opFortify) opFortify.value = d.overpower.current_fortify;
    }

    updateCount();
  }

  document.addEventListener('DOMContentLoaded', () => {
    setupDynamicRows('affix');
    setupDynamicRows('global');
    restoreForm();
    bindRowRemoval(document);
    setupClassAutoFill();
    setupAutoSave();
    setupD2CoreImport();
    updateCount();
  });
})();
