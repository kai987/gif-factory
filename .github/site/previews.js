// Keep stills on touch devices. The original full-size link also works without JS.
if (matchMedia('(hover: hover) and (prefers-reduced-motion: no-preference)').matches) {
  for (const image of document.querySelectorAll('img[data-motion]')) {
    const poster = image.src;
    const link = image.closest('a');
    link.addEventListener('pointerenter', () => { image.src = image.dataset.motion; });
    link.addEventListener('pointerleave', () => { image.src = poster; });
  }
}
