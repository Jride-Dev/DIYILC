/* Progressive enhancement only: navigation, image enlargement, public checksums. */
document.documentElement.classList.add('js');
const menu = document.querySelector('.menu-toggle');
const nav = document.querySelector('#primary-nav');
function closeMenu(restoreFocus = false) {
  menu.setAttribute('aria-expanded', 'false');
  nav.dataset.open = 'false';
  if (restoreFocus) menu.focus();
}
menu.hidden = false;
menu.addEventListener('click', () => {
  const open = menu.getAttribute('aria-expanded') !== 'true';
  menu.setAttribute('aria-expanded', String(open));
  nav.dataset.open = String(open);
});
nav.addEventListener('click', event => { if (event.target.closest('a')) closeMenu(); });
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && menu.getAttribute('aria-expanded') === 'true') closeMenu(true);
});
matchMedia('(min-width: 901px)').addEventListener('change', () => closeMenu());

const galleryTriggers = [...document.querySelectorAll('a[data-gallery]')];
const gallery = [...new Map(galleryTriggers.map(item => [item.href, item])).values()];
const dialog = document.querySelector('#screenshot-dialog');
const image = document.querySelector('#enlarged-image');
const caption = document.querySelector('#screenshot-caption');
const original = dialog.querySelector('.original-image');
let current = 0;
let trigger;
function showImage(index) {
  current = (index + gallery.length) % gallery.length;
  const item = gallery[current];
  image.src = item.href;
  image.alt = item.querySelector('img').alt;
  caption.textContent = item.dataset.caption;
  original.href = item.href;
}
if (typeof dialog.showModal === 'function') {
  galleryTriggers.forEach(item => item.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    trigger = item;
    showImage(gallery.findIndex(entry => entry.href === item.href));
    dialog.showModal();
  }));
  dialog.querySelector('.dialog-close').addEventListener('click', () => dialog.close());
  dialog.querySelector('.gallery-previous').addEventListener('click', () => showImage(current - 1));
  dialog.querySelector('.gallery-next').addEventListener('click', () => showImage(current + 1));
  dialog.addEventListener('keydown', event => {
    if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      event.preventDefault();
      showImage(current + (event.key === 'ArrowLeft' ? -1 : 1));
    }
  });
  dialog.addEventListener('click', event => { if (event.target === dialog) dialog.close(); });
  dialog.addEventListener('close', () => trigger?.focus());
}

const status = document.querySelector('#copy-status');
document.querySelectorAll('[data-copy]').forEach(button => {
  button.hidden = false;
  button.addEventListener('click', async () => {
    const text = document.getElementById(button.dataset.copy).textContent.trim();
    try {
      if (!navigator.clipboard) throw new Error('Clipboard unavailable');
      await navigator.clipboard.writeText(text);
      status.textContent = 'Checksum copied.';
      button.textContent = 'Copied';
    } catch {
      status.textContent = 'Select and copy the checksum text shown above.';
      button.textContent = 'Select checksum above';
    }
  });
});
