/* Khabar — landing page. Water gauge animation and smooth scrolling. */
(function () {
  'use strict';

  var water = document.getElementById('water');
  var reading = document.getElementById('reading');

  // Gauge scale: 0 cm at the bottom, 400 cm at the top. Danger line at 310 cm.
  var MAX_CM = 400;
  var DANGER_CM = 310;
  var level = 76; // percent of panel height

  function render() {
    if (water) { water.style.setProperty('--level', level.toFixed(1) + '%'); }
    if (reading) {
      var cm = Math.round((level / 100) * MAX_CM);
      reading.textContent = cm;
      if (cm >= DANGER_CM) { reading.classList.add('is-danger'); }
      else { reading.classList.remove('is-danger'); }
    }
  }

  if (water) {
    render();
    setInterval(function () {
      var step = (Math.random() * 3.2) - 1.4;
      level += step;
      if (level > 82) { level = 82 - Math.random(); }
      if (level < 70) { level = 70 + Math.random(); }
      render();
    }, 2000);
  }

  // Smooth scroll for in-page nav links.
  var links = document.querySelectorAll('a[href^="#"]');
  for (var i = 0; i < links.length; i++) {
    links[i].addEventListener('click', function (e) {
      var id = this.getAttribute('href');
      if (!id || id === '#') { return; }
      var target = document.querySelector(id);
      if (!target) { return; }
      e.preventDefault();
      window.scrollTo({ top: target.offsetTop - 72, behavior: 'smooth' });
    });
  }
})();
