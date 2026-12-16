/**
 * SurveyGuard-KR: LimeSurvey Client-Side Paradata & SG1 Token Collector
 *
 * Copyright (c) 2026 Potcream (SurveyGuard-KR).
 * Academic & Non-Commercial Research Only; commercial use & redistribution prohibited without permission.
 *
 * Installation (LimeSurvey):
 * 1. Add a hidden Short Free Text question (e.g., code: sg_token) in your survey.
 * 2. Paste this script inside <script>...</script> in the survey theme's custom.js
 *    or in the question source (with XSS filter allowing script, or theme JS).
 * 3. Zero external requests, zero PII, records compact SG1 token into the hidden field.
 */
(function () {
  'use strict';

  var PREFIX = 'sg_';
  var QUESTION_CODE = PREFIX + 'token';
  var STORAGE_KEY = PREFIX + 'ls_paradata_v1';

  function crc16CcittFalse(str) {
    var crc = 0xffff;
    for (var i = 0; i < str.length; i++) {
      crc ^= (str.charCodeAt(i) & 0xff) << 8;
      for (var b = 0; b < 8; b++) {
        crc = (crc & 0x8000) ? ((crc << 1) ^ 0x1021) : (crc << 1);
        crc &= 0xffff;
      }
    }
    return crc.toString(16).padStart(4, '0');
  }

  function detectDeviceMismatch() {
    try {
      var ua = navigator.userAgent || '';
      var pf = (navigator.platform || '').toLowerCase();
      if (window.innerWidth === 0 || window.innerHeight === 0 || (window.screen && screen.width === 0)) {
        return 1;
      }
      if (/Android/i.test(ua) && /win|mac/i.test(pf)) return 1;
      if (/(iPhone|iPad)/i.test(ua) && !/iphone|ipad|mac|ios/i.test(pf)) return 1;
      if (/Safari/i.test(ua) && /Android/i.test(ua) && !/Chrome|Edg/i.test(ua)) return 1;
    } catch (_) {
      return 0;
    }
    return 0;
  }

  function loadState() {
    var now = Date.now();
    try {
      var raw = sessionStorage.getItem(STORAGE_KEY);
      if (raw) {
        var parsed = JSON.parse(raw);
        if (parsed && Array.isArray(parsed.screens)) {
          return parsed;
        }
      }
    } catch (_) {}
    return {
      flowStartEpoch: now,
      screens: [],
      pointerMoves: 0,
      zeroCoordClicks: 0,
      pasteCount: 0,
      usedSwitch: 0,
      gateCheckFail: 0
    };
  }

  function saveState(state) {
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (_) {}
  }

  function computeStats(state, currentScreenMs) {
    var arr = state.screens.slice();
    if (typeof currentScreenMs === 'number' && currentScreenMs >= 0) {
      arr.push(Math.round(currentScreenMs));
    }
    if (arr.length === 0) {
      arr.push(0);
    }
    var minMs = arr[0];
    var sum = 0;
    for (var i = 0; i < arr.length; i++) {
      if (arr[i] < minMs) minMs = arr[i];
      sum += arr[i];
    }
    var mean = sum / arr.length;
    var variance = 0;
    for (var j = 0; j < arr.length; j++) {
      var d = arr[j] - mean;
      variance += d * d;
    }
    variance /= arr.length;
    var cv = mean > 0 ? Math.sqrt(variance) / mean : 0;
    var elapsedMs = Math.max(0, Date.now() - state.flowStartEpoch);
    return {
      elapsedMs: elapsedMs,
      minScreenMs: minMs,
      cvScreen: cv
    };
  }

  function buildSg1Token(state, currentScreenMs) {
    var stats = computeStats(state, currentScreenMs);
    var elapsedDs = Math.min(36000, Math.max(0, Math.round(stats.elapsedMs / 100)));
    var minCs = Math.min(60000, Math.max(0, Math.round(stats.minScreenMs / 10)));
    var cvBp = Math.min(999, Math.max(0, Math.round(stats.cvScreen * 100)));
    var ptrBucket = Math.min(999, Math.max(0, Math.round(state.pointerMoves)));

    var ua = navigator.userAgent || '';
    var flags = 0;
    if (navigator.webdriver) flags |= 0x01;
    if (/HeadlessChrome|HeadlessEdg/i.test(ua)) flags |= 0x02;
    if (detectDeviceMismatch()) flags |= 0x04;
    if (state.zeroCoordClicks > 0) flags |= 0x08;
    if (state.pasteCount > 0) flags |= 0x10;
    if (state.usedSwitch) flags |= 0x20;
    if (state.gateCheckFail) flags |= 0x40;

    var flagsHex = (flags & 0x7f).toString(16).padStart(2, '0');
    var payload = 'SG1.' + elapsedDs + '.' + minCs + '.' + cvBp + '.' + ptrBucket + '.' + flagsHex;
    var crcHex = crc16CcittFalse(payload);
    return payload + '.' + crcHex;
  }

  function findTargetInput() {
    var selectors = [
      'input[data-sg-token="1"]',
      '[data-sg-code="' + QUESTION_CODE + '"] input[type="text"]',
      'input[name="' + QUESTION_CODE + '"]',
      'input[id^="answer"][id$="' + QUESTION_CODE + '"]',
      '.sg-token-question input[type="text"]',
      '.sg-token-question textarea'
    ];
    for (var i = 0; i < selectors.length; i++) {
      var el = document.querySelector(selectors[i]);
      if (el) return el;
    }
    var labels = document.querySelectorAll('.question-container, .question-wrapper');
    for (var j = 0; j < labels.length; j++) {
      var codeEl = labels[j].querySelector('.question-code, [data-qcode]');
      if (codeEl && (codeEl.textContent || '').trim() === QUESTION_CODE) {
        var inp = labels[j].querySelector('input[type="text"], textarea');
        if (inp) return inp;
      }
    }
    return null;
  }

  var state = loadState();
  var screenStartPerf = performance.now();
  var lastLabelTs = 0;
  var flushed = false;

  document.addEventListener('pointermove', function () {
    state.pointerMoves += 1;
  }, { passive: true });

  document.addEventListener('click', function (e) {
    if (e.target && e.target.tagName === 'LABEL') {
      lastLabelTs = performance.now();
    }
    if (e.target && e.target.tagName === 'INPUT' && performance.now() - lastLabelTs < 40) {
      return;
    }
    if (e.target && e.target.closest && e.target.closest('[data-sg-switch], .sg-switch-btn')) {
      state.usedSwitch = 1;
    }
    if (!(e.isTrusted && (e.clientX > 0 || e.clientY > 0))) {
      state.zeroCoordClicks += 1;
    }
  }, true);

  document.addEventListener('paste', function () {
    state.pasteCount += 1;
  });

  function writeTokenOnTransition() {
    if (flushed) return;
    flushed = true;
    var dur = Math.max(0, Math.round(performance.now() - screenStartPerf));
    state.screens.push(dur);
    saveState(state);
    var token = buildSg1Token(state);
    var target = findTargetInput();
    if (target) {
      target.value = token;
      try {
        target.dispatchEvent(new Event('input', { bubbles: true }));
        target.dispatchEvent(new Event('change', { bubbles: true }));
      } catch (_) {}
    }
  }

  function bindSubmit() {
    var form = document.getElementById('limesurvey') || document.querySelector('form[name="limesurvey"]');
    if (form) {
      form.addEventListener('submit', writeTokenOnTransition);
    }
    var nextBtn = document.getElementById('ls-button-submit');
    if (nextBtn) {
      nextBtn.addEventListener('click', writeTokenOnTransition);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindSubmit);
  } else {
    bindSubmit();
  }

  window.addEventListener('pagehide', function () {
    saveState(state);
  });
})();
