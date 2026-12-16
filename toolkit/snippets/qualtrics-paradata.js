/**
 * SurveyGuard-KR: Qualtrics Client-Side Paradata & SG1 Token Collector
 *
 * Copyright (c) 2026 Potcream (SurveyGuard-KR).
 * Academic & Non-Commercial Research Only; commercial use & redistribution prohibited without permission.
 *
 * Installation (Qualtrics):
 * 1. Survey Flow -> Add "Embedded Data" block at the very top with field: sg_token (or <prefix>token).
 * 2. Look & Feel -> General -> Header (Source view) -> wrap this script in <script>...</script>.
 * 3. Zero external requests, zero PII, uses sessionStorage across pages only.
 */
(function () {
  'use strict';

  var PREFIX = 'sg_';
  var STORAGE_KEY = PREFIX + 'paradata_state_v1';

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

  var state = loadState();
  var screenStartPerf = performance.now();
  var lastLabelTs = 0;
  var flushedForPage = false;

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

  function commitPageAndWriteEmbedded() {
    if (flushedForPage) return;
    flushedForPage = true;
    var dur = Math.max(0, Math.round(performance.now() - screenStartPerf));
    state.screens.push(dur);
    saveState(state);
    var token = buildSg1Token(state);
    if (typeof Qualtrics !== 'undefined' && Qualtrics.SurveyEngine && typeof Qualtrics.SurveyEngine.setEmbeddedData === 'function') {
      Qualtrics.SurveyEngine.setEmbeddedData(PREFIX + 'token', token);
    }
  }

  function bindQualtricsHooks() {
    if (typeof Qualtrics !== 'undefined' && Qualtrics.SurveyEngine) {
      if (typeof Qualtrics.SurveyEngine.addOnload === 'function') {
        Qualtrics.SurveyEngine.addOnload(function () {
          flushedForPage = false;
          screenStartPerf = performance.now();
        });
      }
      if (typeof Qualtrics.SurveyEngine.addOnPageSubmit === 'function') {
        Qualtrics.SurveyEngine.addOnPageSubmit(function () {
          commitPageAndWriteEmbedded();
        });
      }
    }
  }

  bindQualtricsHooks();
  window.addEventListener('pagehide', function () {
    saveState(state);
  });
})();
