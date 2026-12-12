'use strict';
const id = name => document.getElementById(name);
const menu = document.querySelector('.menu');
const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
function menuState(open) {
  menu.setAttribute('aria-expanded', String(open));
  menu.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
}
menu.addEventListener('click', () => menuState(menu.getAttribute('aria-expanded') !== 'true'));
document.addEventListener('click', e => {
  if (!menu.contains(e.target)) menuState(false);
});
document.addEventListener('focusin', e => {
  if (!e.target.closest('.top')) menuState(false);
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && menu.getAttribute('aria-expanded') === 'true') {
    menuState(false);
    menu.focus();
  }
});
window.matchMedia('(max-width:46rem)').addEventListener('change', () => menuState(false));
window.addEventListener('pageshow', () => menuState(false));
document.querySelectorAll('dialog').forEach(dialog => {
  dialog.querySelectorAll('[data-close]').forEach(button => button.addEventListener('click', () => dialog.close()));
  dialog.addEventListener('click', event => {
    if (event.target !== dialog) return;
    const rect = dialog.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) dialog.close();
  });
});

if (id('music')) {
  const music = id('music');
  const play = id('sound-button');
  music.volume = .5;
  function showMusicStatus() {
    play.setAttribute('aria-pressed', String(!music.paused));
    play.title = music.paused ? 'Play background music' : 'Pause background music';
    play.querySelector('span').textContent = music.paused ? 'Music off' : 'Music on';
  }
  music.addEventListener('playing', showMusicStatus);
  music.addEventListener('pause', showMusicStatus);
  play.addEventListener('click', async () => {
    if (!music.paused) {music.pause();return;}
    try {await music.play();}
    catch {
      play.querySelector('span').textContent = 'Retry music';
      play.title = 'Audio unavailable. Retry playback';
      play.setAttribute('aria-pressed','false');
    }
  });
  window.addEventListener('pagehide', () => music.pause());
}

if (id('stamp')) {
  const stamp = id('stamp');
  stamp.volume = .25;
  document.querySelectorAll('[data-open]').forEach(button => {
    const cv = id(button.dataset.open);
    button.addEventListener('click', () => {
      cv.showModal();
      cv.querySelector('.cv-scroll').scrollTop = 0;
      if (!reduced.matches) {
        stamp.currentTime = 0;
        stamp.play().catch(() => {});
      }
    });
    cv.addEventListener('close', () => stamp.pause());
  });
  const orientation = id('game');
  const statusText = id('orient-label');
  const heading = id('orient-heading');
  let timer;
  id('orient').addEventListener('click', () => {
    let seconds = 3;
    heading.textContent = 'Orientation check';
    orientation.classList.remove('done');
    id('stop-turn').textContent = 'Skip';
    const count = () => {
      statusText.textContent = 'The logo is upside down! Back in ' + seconds + (seconds === 1 ? ' second.' : ' seconds.');
    };
    count();
    orientation.showModal();
    document.body.classList.add('turn');
    timer = window.setInterval(() => {
      seconds -= 1;
      if (seconds > 0) {count();return;}
      clearInterval(timer);
      document.body.classList.remove('turn');
      orientation.classList.add('done');
      heading.textContent = 'Back on our feet!';
      statusText.textContent = 'Thanks for playing. The team is right side up again.';
      id('stop-turn').textContent = 'Continue';
    },1000);
  });
  orientation.addEventListener('close', () => {
    window.clearInterval(timer);
    document.body.classList.remove('turn');
  });
}

if (id('copy-email')) {
  const copy = id('copy-email');
  const address = document.querySelector('.email-line a');
  const result = document.querySelector('.copy-result');
  let cleanup;
  copy.addEventListener('click', async () => {
    clearTimeout(cleanup);
    try {
      await navigator.clipboard.writeText(address.textContent);
      result.textContent = 'Email address copied.';
    } catch {
      const range = document.createRange();
      range.selectNodeContents(address);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      result.textContent = 'Address selected. Choose Copy on your device.';
    }
    cleanup = window.setTimeout(() => {result.textContent = '';},4000);
  });
}

if (id('viewer')) {
  const viewer = id('viewer');
  const photo = id('large-photo');
  const thumbs = Array.from(document.querySelectorAll('.thumb'));
  let index = 0;
  let start = null;
  function view(i) {
    index = (i + thumbs.length) % thumbs.length;
    const link = thumbs[index];
    const preview = link.querySelector('img');
    photo.alt = preview.alt;
    photo.src = link.href;
    id('counter').textContent = (index + 1) + ' / ' + thumbs.length;
    id('photo-caption').textContent = preview.alt;
  }
  photo.addEventListener('error', () => {
    const thumb = thumbs[index].querySelector('img');
    if (photo.src !== thumb.src) photo.src = thumb.src;
  });
  thumbs.forEach((link, i) => {
    link.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      view(i);
      viewer.showModal();
    });
  });
  id('prev').addEventListener('click', () => view(index - 1));
  id('next').addEventListener('click', () => view(index + 1));
  viewer.addEventListener('keydown', e => {
    if (e.key === 'ArrowLeft') view(index - 1);
    if (e.key === 'ArrowRight') view(index + 1);
  });
  photo.addEventListener('touchstart', e => {start=e.touches.length===1?e.touches[0]:null;},{passive:true});
  photo.addEventListener('touchend', e => {
    if (!start) return;
    const dx = e.changedTouches[0].clientX - start.clientX;
    const dy = e.changedTouches[0].clientY - start.clientY;
    if (Math.abs(dx) > 45 && Math.abs(dx) > 1.4 * Math.abs(dy)) view(index + (dx < 0 ? 1 : -1));
    start = null;
  },{passive:true});
}
