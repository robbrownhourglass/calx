/*
 * calx-static.js
 * Stand-ins for Elementor Pro front-end modules that were not preserved by the Wayback Machine
 * (Pro loads them lazily, so they were never captured): nav menu toggle, gallery grid,
 * slides, and the contact form (there is no server on GitHub Pages).
 */
(function () {
  'use strict';

  var CONTACT_EMAIL = 'calxrestoration@gmail.com';

  function each(sel, fn, root) {
    Array.prototype.forEach.call((root || document).querySelectorAll(sel), fn);
  }

  function settings(el) {
    try { return JSON.parse(el.getAttribute('data-settings') || '{}'); } catch (e) { return {}; }
  }

  /* ---------- Nav menu (desktop dropdowns + mobile burger) ---------- */
  function initNav() {
    each('.elementor-widget-nav-menu', function (w) {
      var toggle = w.querySelector('.elementor-menu-toggle');
      var dropdown = w.querySelector('.elementor-nav-menu--dropdown');
      if (!toggle || !dropdown) return;
      toggle.setAttribute('role', 'button');
      toggle.setAttribute('tabindex', '0');
      toggle.setAttribute('aria-expanded', 'false');
      function stretch() {
        // Pro's "stretch" option: dropdown spans the full viewport width under the header
        if (!w.classList.contains('elementor-nav-menu--stretch')) return;
        dropdown.style.width = document.documentElement.clientWidth + 'px';
        dropdown.style.left = '0px';
        var left = dropdown.getBoundingClientRect().left;
        dropdown.style.left = -left + 'px';
        dropdown.style.top = '100%';
      }
      window.addEventListener('resize', function () {
        if (toggle.classList.contains('elementor-active')) stretch();
      });
      function flip() {
        var open = !toggle.classList.contains('elementor-active');
        if (open) stretch();
        toggle.classList.toggle('elementor-active', open);
        toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
        dropdown.setAttribute('aria-hidden', open ? 'false' : 'true');
      }
      toggle.addEventListener('click', flip);
      toggle.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); flip(); }
      });
    });
    each('.elementor-nav-menu--main .menu-item-has-children', function (li) {
      li.addEventListener('mouseenter', function () { li.classList.add('calx-open'); });
      li.addEventListener('mouseleave', function () { li.classList.remove('calx-open'); });
    });
  }

  /* ---------- Gallery widget (Pro) ---------- */
  function initGalleries() {
    each('.elementor-widget-gallery', function (w) {
      var s = settings(w);
      var c = w.querySelector('.elementor-gallery__container');
      if (!c) return;
      c.classList.add('calx-gallery');
      c.style.setProperty('--calx-cols', s.columns || 4);
      c.style.setProperty('--calx-cols-tablet', s.columns_tablet || 2);
      c.style.setProperty('--calx-cols-mobile', s.columns_mobile || 1);
      if (s.gap && s.gap.size != null) c.style.setProperty('--calx-gap', s.gap.size + 'px');
      var ratio = (s.aspect_ratio || '4:3').split(':');
      c.style.setProperty('--calx-ratio', ratio[0] + ' / ' + ratio[1]);
      each('.e-gallery-image', function (img) {
        var src = img.getAttribute('data-thumbnail');
        if (src) img.style.backgroundImage = 'url("' + src + '")';
      }, c);
    });
  }

  /* ---------- Slides widget (Pro) ---------- */
  function initSlides() {
    each('.elementor-widget-slides', function (w) {
      var s = settings(w);
      var container = w.querySelector('.swiper-container');
      if (!container) return;
      var slides = container.querySelectorAll('.swiper-slide');
      if (!slides.length) return;
      var i = 0;
      container.classList.add('calx-slides');
      slides[0].classList.add('calx-active');
      function go(n) {
        slides[i].classList.remove('calx-active');
        i = (n + slides.length) % slides.length;
        slides[i].classList.add('calx-active');
      }
      var prev = w.querySelector('.elementor-swiper-button-prev');
      var next = w.querySelector('.elementor-swiper-button-next');
      if (prev) prev.addEventListener('click', function () { go(i - 1); });
      if (next) next.addEventListener('click', function () { go(i + 1); });
      if (s.autoplay === 'yes') {
        var timer = setInterval(function () { go(i + 1); }, s.autoplay_speed || 5000);
        if (s.pause_on_hover === 'yes') {
          w.addEventListener('mouseenter', function () { clearInterval(timer); });
        }
      }
    });
  }

  /* ---------- Contact forms ---------- */
  function initForms() {
    each('form.elementor-form', function (form) {
      form.setAttribute('action', 'mailto:' + CONTACT_EMAIL);
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        var get = function (sel) {
          var el = form.querySelector(sel);
          return el ? el.value.trim() : '';
        };
        var name = get('input[type=text]');
        var email = get('input[type=email]');
        var texts = form.querySelectorAll('input[type=text]');
        var subject = texts.length > 1 ? texts[1].value.trim() : 'Website enquiry';
        var message = get('textarea');
        var tel = get('input[type=tel]');
        var body = message + '\n\n' + name + (email ? '\n' + email : '') + (tel ? '\n' + tel : '');
        window.location.href = 'mailto:' + CONTACT_EMAIL +
          '?subject=' + encodeURIComponent(subject || 'Website enquiry') +
          '&body=' + encodeURIComponent(body);
        var note = form.querySelector('.calx-form-note');
        if (!note) {
          note = document.createElement('div');
          note.className = 'calx-form-note elementor-message elementor-message-success';
          form.appendChild(note);
        }
        note.textContent = 'Your email app should open with this message ready to send. ' +
          'If it does not, email us directly at ' + CONTACT_EMAIL + '.';
      });
    });
  }

  function init() {
    initNav();
    initGalleries();
    initSlides();
    initForms();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
