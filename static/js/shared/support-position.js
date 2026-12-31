(function () {
  'use strict';

  const button = document.querySelector('.tb-whatsapp-support');
  if (!button) return;

  const STORAGE_KEY = (window.Trashbolt &&
    window.Trashbolt.keys &&
    window.Trashbolt.keys.SUPPORT_POSITION) || 'tb_support_position';
  const DRAG_THRESHOLD = 6;
  let suppressClick = false;
  let drag = null;
  let lastPointer = null;

  function readPosition() {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return null;
      const position = JSON.parse(raw);
      return position &&
        Number.isFinite(position.left) &&
        Number.isFinite(position.top)
        ? position
        : null;
    } catch (_) {
      return null;
    }
  }

  function savePosition(left, top) {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ left, top }));
    } catch (_) {
      // Storage can be unavailable; the control remains fully usable in memory.
    }
  }

  function viewportSize() {
    const root = document.documentElement;
    return {
      width: root.clientWidth || window.innerWidth,
      height: root.clientHeight || window.innerHeight
    };
  }

  function clampPosition(left, top) {
    const rect = button.getBoundingClientRect();
    const width = rect.width || 52;
    const height = rect.height || 52;
    const viewport = viewportSize();
    const maxLeft = Math.max(0, viewport.width - width);
    const maxTop = Math.max(0, viewport.height - height);
    return {
      left: Math.min(Math.max(0, left), maxLeft),
      top: Math.min(Math.max(0, top), maxTop)
    };
  }

  function setPosition(left, top) {
    const clamped = clampPosition(left, top);
    button.style.left = clamped.left + 'px';
    button.style.top = clamped.top + 'px';
    button.style.right = 'auto';
    button.style.bottom = 'auto';
  }

  function restoreOrClamp() {
    const saved = readPosition();
    if (saved) {
      setPosition(saved.left, saved.top);
    } else {
      // Preserve the stylesheet's existing viewport-dependent default position.
      button.style.right = '';
      button.style.bottom = '';
      button.style.left = '';
      button.style.top = '';

      const rect = button.getBoundingClientRect();
      const clamped = clampPosition(rect.left, rect.top);
      if (Math.abs(rect.left - clamped.left) > 1 ||
          Math.abs(rect.top - clamped.top) > 1) {
        setPosition(clamped.left, clamped.top);
      }
    }
    fitExpandedControl();
  }

  function fitExpandedControl() {
    if (!button.matches(':hover') &&
        !button.matches(':focus-visible') &&
        !button.matches(':active')) return;

    button.classList.add('is-expanded');

    function fit() {
      const viewport = viewportSize();
      const expandedWidth = Math.min(183, Math.max(52, viewport.width - 32));
      const rect = button.getBoundingClientRect();
      if (button.style.right !== 'auto') {
        if (rect.right > viewport.width) {
          const rightOffset = parseFloat(window.getComputedStyle(button).right) || 0;
          button.style.right =
            (window.innerWidth - viewport.width + rightOffset) + 'px';
        }
      } else {
        const maxLeft = Math.max(0, viewport.width - expandedWidth);
        const left = Math.min(rect.left, maxLeft);
        if (Math.abs(left - rect.left) > 1) {
          setPosition(left, rect.top);
          savePosition(left, rect.top);
        }
      }
      if (rect.top < 0) setPosition(button.getBoundingClientRect().left, 16);
    }

    window.requestAnimationFrame(fit);
    window.setTimeout(fit, 220);
  }

  function updateExpandedState() {
    window.setTimeout(function () {
      const focused = button.matches(':focus-visible');
      const active = button.matches(':active');
      const rect = button.getBoundingClientRect();
      const pointerInside = lastPointer &&
        lastPointer.x >= rect.left && lastPointer.x <= rect.right &&
        lastPointer.y >= rect.top && lastPointer.y <= rect.bottom;

      if (focused || active || button.matches(':hover') || pointerInside) {
        fitExpandedControl();
      } else {
        button.classList.remove('is-expanded');
      }
    }, 240);
  }

  function startDrag(event) {
    if (event.pointerType === 'mouse' && event.button !== 0) return;

    lastPointer = { x: event.clientX, y: event.clientY };
    const rect = button.getBoundingClientRect();
    drag = {
      pointerId: event.pointerId,
      offsetX: event.clientX - rect.left,
      offsetY: event.clientY - rect.top,
      startX: event.clientX,
      startY: event.clientY,
      moved: false
    };
    suppressClick = false;

    try {
      button.setPointerCapture(event.pointerId);
    } catch (_) {
      // Pointer capture is optional when the browser does not support it.
    }
    fitExpandedControl();
  }

  function moveDrag(event) {
    if (!drag || event.pointerId !== drag.pointerId) return;

    const distance = Math.hypot(
      event.clientX - drag.startX,
      event.clientY - drag.startY
    );
    if (distance >= DRAG_THRESHOLD) {
      if (!drag.moved) {
        const iconRect = button.querySelector('i').getBoundingClientRect();
        const circleLeft = iconRect.left + iconRect.width / 2 - 26;
        const circleTop = iconRect.top + iconRect.height / 2 - 26;
        button.classList.add('is-dragging');
        button.classList.remove('is-expanded');
        const circlePosition = clampPosition(circleLeft, circleTop);
        drag.offsetX = drag.startX - circlePosition.left;
        drag.offsetY = drag.startY - circlePosition.top;
        setPosition(circlePosition.left, circlePosition.top);
        drag.moved = true;
        suppressClick = true;
      }
    }
    if (!drag.moved) return;

    event.preventDefault();
    setPosition(
      event.clientX - drag.offsetX,
      event.clientY - drag.offsetY
    );
  }

  function endDrag(event) {
    if (!drag || event.pointerId !== drag.pointerId) return;

    if (drag.moved) {
      const rect = button.getBoundingClientRect();
      savePosition(rect.left, rect.top);
      suppressClick = true;
    }

    button.classList.remove('is-dragging');
    try {
      if (button.hasPointerCapture(event.pointerId)) {
        button.releasePointerCapture(event.pointerId);
      }
    } catch (_) {
      // Pointer capture cleanup is best effort.
    }
    drag = null;
    updateExpandedState();

    if (suppressClick) {
      window.setTimeout(function () {
        suppressClick = false;
      }, 250);
    }
  }

  button.addEventListener('pointerdown', startDrag);
  button.addEventListener('pointermove', moveDrag);
  button.addEventListener('pointerup', endDrag);
  button.addEventListener('pointercancel', endDrag);
  button.addEventListener('dragstart', function (event) {
    event.preventDefault();
  });
  button.addEventListener('click', function (event) {
    if (suppressClick) event.preventDefault();
  });
  document.addEventListener('pointermove', function (event) {
    if (event.pointerType === 'mouse' || event.pointerType === 'pen') {
      lastPointer = { x: event.clientX, y: event.clientY };
    }
  });

  button.addEventListener('keydown', function (event) {
    if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(event.key)) {
      return;
    }

    event.preventDefault();
    const step = event.shiftKey ? 24 : 10;
    const rect = button.getBoundingClientRect();
    let left = rect.left;
    let top = rect.top;
    if (event.key === 'ArrowLeft') left -= step;
    if (event.key === 'ArrowRight') left += step;
    if (event.key === 'ArrowUp') top -= step;
    if (event.key === 'ArrowDown') top += step;

    setPosition(left, top);
    const clamped = button.getBoundingClientRect();
    savePosition(clamped.left, clamped.top);
  });

  ['mouseenter', 'focus'].forEach(function (eventName) {
    button.addEventListener(eventName, fitExpandedControl);
  });
  ['mouseleave', 'blur'].forEach(function (eventName) {
    button.addEventListener(eventName, updateExpandedState);
  });

  window.addEventListener('resize', restoreOrClamp);
  window.addEventListener('orientationchange', restoreOrClamp);
  restoreOrClamp();
})();
