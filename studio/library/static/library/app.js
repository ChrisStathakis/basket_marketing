/* small UX helpers: dialogs, toasts, confirm */
(() => {
  // auto-hide toasts
  document.querySelectorAll('.toast').forEach((t) => setTimeout(() => t.classList.add('hide'), 4500));

  // open / close dialogs
  document.addEventListener('click', (e) => {
    const opener = e.target.closest('[data-open]');
    if (opener) {
      const dlg = document.getElementById(opener.dataset.open);
      if (dlg && dlg.showModal) dlg.showModal();
      return;
    }
    const closer = e.target.closest('[data-close]');
    if (closer) {
      const dlg = closer.closest('dialog');
      if (dlg) dlg.close();
    }
  });

  // confirm before a real (non dry-run) publish
  document.querySelectorAll('form[data-confirm]').forEach((f) => {
    f.addEventListener('submit', (e) => {
      const dry = f.querySelector('input[name="dry"]');
      if (dry && dry.checked) return;
      if (!window.confirm(f.dataset.confirm)) e.preventDefault();
    });
  });

  // fill the shared "edit" dialog from the asset card
  document.querySelectorAll('[data-edit]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const el = btn.closest('.asset');
      if (!el) return;
      const d = el.dataset;
      const dlg = document.getElementById('dlg-edit');
      if (!dlg) return;
      dlg.querySelector('[name="id"]').value = d.id || '';
      dlg.querySelector('[name="status"]').value = d.status || 'draft';
      dlg.querySelector('[name="note"]').value = d.note || '';
      dlg.querySelector('[name="scheduled_for"]').value = d.sched || '';
      dlg.querySelector('[name="posted"]').checked = d.posted === '1';
      dlg.querySelectorAll('input[name^="pf_"]').forEach((cb) => {
        cb.checked = (d.platforms || '').split(',').includes(cb.value);
      });
      const lbl = dlg.querySelector('[data-edit-label]');
      if (lbl) lbl.textContent = d.label || '';
      dlg.showModal();
    });
  });

  // fill the shared "publish" dialog
  document.querySelectorAll('[data-post]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const el = btn.closest('.asset');
      if (!el) return;
      const dlg = document.getElementById('dlg-publish');
      if (!dlg) return;
      dlg.querySelector('[name="id"]').value = el.dataset.id || '';
      dlg.querySelector('[name="platform"]').value = btn.dataset.post || 'instagram';
      const lbl = dlg.querySelector('[data-post-label]');
      if (lbl) lbl.textContent = el.dataset.label || '';
      const plat = dlg.querySelector('[data-post-platform]');
      if (plat) plat.textContent = btn.dataset.post === 'facebook' ? 'Facebook' : 'Instagram';
      dlg.showModal();
    });
  });

  // caption preview inside the publish dialog (from data-caption)
  const pub = document.getElementById('dlg-publish');
  if (pub) {
    const ta = pub.querySelector('textarea[name="caption"]');
    document.querySelectorAll('[data-post]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const el = btn.closest('.asset');
        if (ta && el) ta.value = el.dataset.caption || '';
      });
    });
  }
})();
