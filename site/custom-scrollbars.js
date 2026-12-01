(() => {
  'use strict';
  const labels = {
    zh: { pageY: '页面纵向滚动', pageX: '页面横向滚动', map: '键盘图横向滚动', lesson: '教学内容滚动', practice: '试打框内容滚动' },
    en: { pageY: 'Page vertical scroll', pageX: 'Page horizontal scroll', map: 'Keyboard map horizontal scroll', lesson: 'Lesson content scroll', practice: 'Practice field scroll' },
    ja: { pageY: 'ページの縦スクロール', pageX: 'ページの横スクロール', map: 'キー配列の横スクロール', lesson: 'レッスン内容のスクロール', practice: '試し打ち欄のスクロール' },
  };
  const language = () => document.documentElement.lang.split('-')[0];
  const page = document.scrollingElement || document.documentElement;
  const instances = [];
  let frame = 0;

  function scheduleAll() {
    if (frame) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      instances.forEach(instance => instance.update());
    });
  }

  function addRail(target, axis, host, context, documentScroller = false) {
    if (!target || !host) return;
    const rail = document.createElement('div');
    rail.className = `custom-scrollbar custom-scrollbar--${axis} custom-scrollbar--${context}`;
    rail.setAttribute('role', 'scrollbar');
    rail.setAttribute('tabindex', '0');
    rail.setAttribute('aria-orientation', axis);
    rail.setAttribute('aria-valuemin', '0');
    rail.setAttribute('aria-valuenow', '0');
    rail.setAttribute('aria-valuemax', '0');
    rail.setAttribute('aria-hidden', 'true');
    rail.tabIndex = -1;
    rail.classList.add('is-inactive');
    rail.setAttribute('aria-label', (labels[language()] || labels.zh)[context === 'document-y' ? 'pageY' : context === 'document-x' ? 'pageX' : context === 'map' ? 'map' : context === 'modal' ? 'lesson' : 'practice']);
    if (target.id) rail.setAttribute('aria-controls', target.id);
    const track = document.createElement('span');
    track.className = 'custom-scrollbar-track';
    track.setAttribute('aria-hidden', 'true');
    const thumb = document.createElement('span');
    thumb.className = 'custom-scrollbar-thumb';
    thumb.setAttribute('aria-hidden', 'true');
    rail.append(track, thumb);
    host.append(rail);

    const vertical = axis === 'vertical';
    const labelKey = context === 'document-y' ? 'pageY' : context === 'document-x' ? 'pageX' : context === 'map' ? 'map' : context === 'modal' ? 'lesson' : 'practice';
    const getViewport = () => documentScroller
      ? (vertical ? window.innerHeight : window.innerWidth)
      : (vertical ? target.clientHeight : target.clientWidth);
    const getExtent = () => documentScroller
      ? (vertical ? Math.max(document.documentElement.scrollHeight, document.body.scrollHeight) : Math.max(document.documentElement.scrollWidth, document.body.scrollWidth))
      : (vertical ? target.scrollHeight : target.scrollWidth);
    const getPosition = () => documentScroller
      ? (vertical ? window.scrollY : window.scrollX)
      : (vertical ? target.scrollTop : target.scrollLeft);
    const setPosition = value => {
      const max = Math.max(0, getExtent() - getViewport());
      const pos = Math.max(0, Math.min(max, value));
      if (documentScroller) {
        if (vertical) window.scrollTo(window.scrollX, pos);
        else window.scrollTo(pos, window.scrollY);
      } else if (vertical) target.scrollTop = pos;
      else target.scrollLeft = pos;
    };

    let geometry = { length: 0, thumb: 0, max: 0 };
    let drag = null;
    const update = () => {
      rail.setAttribute('aria-label', (labels[language()] || labels.zh)[labelKey]);
      const viewport = getViewport();
      const extent = getExtent();
      const track = vertical ? rail.clientHeight : rail.clientWidth;
      const max = Math.max(0, extent - viewport);
      if (viewport <= 0 || track <= 0 || max < 1) {
        rail.classList.add('is-inactive');
        rail.setAttribute('aria-hidden', 'true');
        rail.tabIndex = -1;
        return;
      }
      rail.classList.remove('is-inactive');
      rail.setAttribute('aria-hidden', 'false');
      rail.tabIndex = 0;
      const thumbLength = Math.min(track, Math.max(30, track * viewport / extent));
      const available = Math.max(0, track - thumbLength);
      const position = Math.min(max, Math.max(0, getPosition()));
      const offset = max ? available * position / max : 0;
      if (vertical) {
        thumb.style.height = `${thumbLength}px`;
        thumb.style.transform = `translate3d(0, ${offset}px, 0)`;
      } else {
        thumb.style.width = `${thumbLength}px`;
        thumb.style.transform = `translate3d(${offset}px, 0, 0)`;
      }
      geometry = { length: track, thumb: thumbLength, max };
      rail.setAttribute('aria-valuemax', String(Math.round(max)));
      rail.setAttribute('aria-valuenow', String(Math.round(position)));
    };
    const seek = coordinate => {
      const origin = vertical ? rail.getBoundingClientRect().top : rail.getBoundingClientRect().left;
      const available = Math.max(1, geometry.length - geometry.thumb);
      const offset = Math.max(0, Math.min(available, coordinate - origin - geometry.thumb / 2));
      setPosition(geometry.max * offset / available);
    };
    rail.addEventListener('scroll', scheduleAll);
    target.addEventListener('scroll', scheduleAll, { passive: true });
    if (target.matches('textarea')) {
      target.addEventListener('input', update);
      target.addEventListener('change', update);
    }
    rail.addEventListener('pointerdown', event => {
      if (event.button !== 0 || geometry.max <= 0) return;
      event.preventDefault();
      const coordinate = vertical ? event.clientY : event.clientX;
      const thumbRect = thumb.getBoundingClientRect();
      const thumbStart = vertical ? thumbRect.top : thumbRect.left;
      const onThumb = event.target === thumb;
      drag = { pointerId: event.pointerId, grab: onThumb ? coordinate - thumbStart : geometry.thumb / 2 };
      rail.setPointerCapture(event.pointerId);
      rail.classList.add('is-dragging');
      if (!onThumb) seek(coordinate);
    });
    rail.addEventListener('pointermove', event => {
      if (!drag || event.pointerId !== drag.pointerId) return;
      const origin = vertical ? rail.getBoundingClientRect().top : rail.getBoundingClientRect().left;
      const available = Math.max(1, geometry.length - geometry.thumb);
      const coordinate = vertical ? event.clientY : event.clientX;
      const offset = Math.max(0, Math.min(available, coordinate - origin - drag.grab));
      setPosition(geometry.max * offset / available);
    });
    const stopDrag = event => {
      if (!drag || event.pointerId !== drag.pointerId) return;
      drag = null;
      rail.classList.remove('is-dragging');
    };
    rail.addEventListener('pointerup', stopDrag);
    rail.addEventListener('pointercancel', stopDrag);
    rail.addEventListener('keydown', event => {
      const viewport = getViewport();
      const position = getPosition();
      const step = Math.max(32, Math.round(viewport * .12));
      const pageStep = Math.max(step, Math.round(viewport * .85));
      let next;
      if (vertical) {
        if (event.key === 'ArrowDown') next = position + step;
        else if (event.key === 'ArrowUp') next = position - step;
        else if (event.key === 'PageDown') next = position + pageStep;
        else if (event.key === 'PageUp') next = position - pageStep;
        else if (event.key === 'Home') next = 0;
        else if (event.key === 'End') next = geometry.max;
      } else {
        if (event.key === 'ArrowRight') next = position + step;
        else if (event.key === 'ArrowLeft') next = position - step;
        else if (event.key === 'PageDown') next = position + pageStep;
        else if (event.key === 'PageUp') next = position - pageStep;
        else if (event.key === 'Home') next = 0;
        else if (event.key === 'End') next = geometry.max;
      }
      if (next !== undefined) {
        event.preventDefault();
        setPosition(next);
      }
    });

    const resize = new ResizeObserver(scheduleAll);
    resize.observe(host);
    if (target !== page) resize.observe(target);
    const changes = new MutationObserver(scheduleAll);
    if (target !== page) changes.observe(target, { childList: true, subtree: true, characterData: true });
    instances.push({ update, target, rail });
    update();
    return rail;
  }

  function wrapTarget(target, context) {
    const wrapper = document.createElement('div');
    wrapper.className = `custom-scrollport custom-scrollport--${context}`;
    target.parentNode.insertBefore(wrapper, target);
    wrapper.append(target);
    return wrapper;
  }

  function install() {
    if (document.getElementById('custom-document-scrollbar')) return;
    const docRailHost = document.body;
    addRail(page, 'vertical', docRailHost, 'document-y', true);
    const pageHorizontal = addRail(page, 'horizontal', docRailHost, 'document-x', true);
    if (pageHorizontal) pageHorizontal.id = 'custom-document-scrollbar-x';
    const map = document.querySelector('.map');
    if (map) addRail(map, 'horizontal', wrapTarget(map, 'horizontal'), 'map');
    const lesson = document.querySelector('.key-lesson-body');
    if (lesson) addRail(lesson, 'vertical', wrapTarget(lesson, 'modal'), 'modal');
    document.querySelectorAll('.practice-pad').forEach(area => {
      const wrapper = wrapTarget(area, 'textarea');
      addRail(area, 'vertical', wrapper, 'textarea');
      area.addEventListener('input', scheduleAll);
      area.addEventListener('change', scheduleAll);
    });
    document.querySelectorAll('.practice-clear').forEach(button => {
      button.addEventListener('click', () => requestAnimationFrame(scheduleAll));
    });
    const pageRail = docRailHost.querySelector('.custom-scrollbar--document-y');
    if (pageRail) pageRail.id = 'custom-document-scrollbar';
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', install, { once: true });
  else install();
  window.addEventListener('resize', scheduleAll, { passive: true });
  window.addEventListener('scroll', scheduleAll, { passive: true });
  window.addEventListener('load', scheduleAll, { once: true });
  if (document.fonts?.ready) document.fonts.ready.then(scheduleAll);
  new MutationObserver(scheduleAll).observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
})();
