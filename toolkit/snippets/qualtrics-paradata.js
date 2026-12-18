/**
 * SurveyGuard-KR: Qualtrics Client-Side Paradata & SG2 (Physical + Korean IME) Collector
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
  var STORAGE_KEY = PREFIX + 'paradata_state_v2';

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

  function medianNum(arr) {
    if (!arr || !arr.length) return 0;
    var s = arr.slice().sort(function (a, b) { return a - b; });
    var mid = Math.floor(s.length / 2);
    return s.length % 2 === 1 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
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
      trustedClicks: 0,
      zeroCoordClicks: 0,
      pasteCount: 0,
      compUpdates: 0,
      hangulCnt: 0,
      touchSession: 0,
      dictationChunks: 0,
      programmaticInserts: 0,
      keydownPrintable: 0,
      keydownTotal: 0,
      inputEvents: 0,
      bulkNoKdFields: 0,
      hoverLatencies: [],
      centroidOffsets: [],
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
    if (arr.length === 0) arr.push(0);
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
    return { elapsedMs: elapsedMs, minScreenMs: minMs, cvScreen: cv };
  }

  function countPageHangul() {
    var cnt = 0;
    var els = document.querySelectorAll('textarea, input[type="text"]');
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      if (el.offsetParent === null) continue;
      var m = String(el.value || '').match(/[가-힣]/g);
      if (m) cnt += m.length;
    }
    return cnt;
  }

  function buildSg2Token(state, currentScreenMs) {
    var stats = computeStats(state, currentScreenMs);
    var elapsedDs = Math.min(36000, Math.max(0, Math.round(stats.elapsedMs / 100)));
    var minCs = Math.min(60000, Math.max(0, Math.round(stats.minScreenMs / 10)));
    var cvBp = Math.min(999, Math.max(0, Math.round(stats.cvScreen * 100)));
    var ptrBucket = Math.min(999, Math.max(0, Math.round(state.pointerMoves)));

    var hCnt = Math.min(999, Math.max(0, Math.round(state.hangulCnt)));
    var imeCompBp = hCnt > 0 ? Math.min(999, Math.round((state.compUpdates / hCnt) * 100)) : 0;
    var hoverMed = state.touchSession ? 0 : Math.min(9999, Math.round(medianNum(state.hoverLatencies)));
    var centMean = state.centroidOffsets.length
      ? (state.centroidOffsets.reduce(function (a, b) { return a + b; }, 0) / state.centroidOffsets.length)
      : 0;
    var centDs = Math.min(999, Math.round(centMean * 10));

    var voiceDictation = (state.pasteCount === 0 && state.programmaticInserts === 0 && state.dictationChunks > 0) ? 1 : 0;
    var ua = navigator.userAgent || '';
    var fl = 0;
    if (navigator.webdriver) fl |= 0x001;
    if (/HeadlessChrome|HeadlessEdg/i.test(ua)) fl |= 0x002;
    if (detectDeviceMismatch()) fl |= 0x004;
    if (state.zeroCoordClicks > 0) fl |= 0x008;
    if (state.pasteCount > 0) fl |= 0x010;
    if (state.usedSwitch) fl |= 0x020;
    if (state.gateCheckFail) fl |= 0x040;
    if (state.touchSession) fl |= 0x080;
    if (hCnt >= 4 && imeCompBp < 30 && !voiceDictation) fl |= 0x100;
    if (!state.touchSession && !state.usedSwitch && state.trustedClicks >= 3 && hoverMed < 20) fl |= 0x200;
    if (!state.usedSwitch && state.trustedClicks >= 3 && centDs <= 20) fl |= 0x400;
    if (voiceDictation) fl |= 0x800;

    var flagsHex = (fl & 0xfff).toString(16).padStart(3, '0');
    var payload = 'SG2.' + elapsedDs + '.' + minCs + '.' + cvBp + '.' + ptrBucket + '.' +
      hCnt + '.' + imeCompBp + '.' + hoverMed + '.' + centDs + '.' + flagsHex;
    return payload + '.' + crc16CcittFalse(payload);
  }

  var state = loadState();
  var screenStartPerf = performance.now();
  var lastLabelTs = 0;
  var lastTrustedKbdTs = 0;
  var flushedForPage = false;
  var hoverMap = new WeakMap();
  function isKbdActKey(k) { return k === 'Enter' || k === ' ' || k === 'Spacebar' || /^Arrow/.test(k || ''); }

  document.addEventListener('keydown', function (e) {
    if (e.isTrusted && isKbdActKey(e.key)) lastTrustedKbdTs = performance.now();
  }, true);
  document.addEventListener('keyup', function (e) {
    if (e.isTrusted && isKbdActKey(e.key)) lastTrustedKbdTs = performance.now();
  }, true);

  document.addEventListener('pointerdown', function (e) {
    if (e.pointerType === 'touch') state.touchSession = 1;
  }, { passive: true });

  document.addEventListener('pointermove', function (e) {
    if (e.pointerType === 'touch') {
      state.touchSession = 1;
      return;
    }
    state.pointerMoves += 1;
  }, { passive: true });

  document.addEventListener('pointerenter', function (e) {
    var el = e.target && e.target.closest ? e.target.closest('label, button, .Selection') : null;
    if (el && (e.target === el || !el.contains(e.relatedTarget))) {
      hoverMap.set(el, performance.now());
    }
  }, true);

  document.addEventListener('click', function (e) {
    if (e.target && e.target.tagName === 'LABEL') lastLabelTs = performance.now();
    if (e.target && e.target.tagName === 'INPUT' && performance.now() - lastLabelTs < 40) return;
    if (e.target && e.target.closest && e.target.closest('[data-sg-switch], .sg-switch-btn')) {
      state.usedSwitch = 1;
    }
    if (e.isTrusted && e.detail === 0 && (performance.now() - lastTrustedKbdTs) <= 450) {
      state.trustedKbdClicks = (state.trustedKbdClicks || 0) + 1;
      return;
    }
    if (e.isTrusted && (e.clientX > 0 || e.clientY > 0)) {
      state.trustedClicks += 1;
    } else {
      state.zeroCoordClicks += 1;
    }
    var el = e.target && e.target.closest ? e.target.closest('label, button, .Selection') : null;
    if (el && state.centroidOffsets.length < 60) {
      var r = el.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && (e.clientX > 0 || e.clientY > 0)) {
        state.centroidOffsets.push(Number(Math.hypot(e.clientX - (r.left + r.width / 2), e.clientY - (r.top + r.height / 2)).toFixed(2)));
      }
      if (!state.touchSession && state.hoverLatencies.length < 60) {
        var ts = hoverMap.get(el);
        state.hoverLatencies.push(ts != null ? Math.max(0, Math.round(performance.now() - ts)) : 0);
      }
    }
  }, true);

  var lastTextFocusTs = 0;
  var fieldStats = new WeakMap();
  var textTargets = new Set();
  function isTextBox(el) {
    return !!(el && (el.tagName === 'TEXTAREA' || (el.tagName === 'INPUT' && (!el.type || el.type === 'text'))));
  }
  function getFieldStat(el) {
    var st = fieldStats.get(el);
    if (!st) {
      st = { kd: 0, inp: 0, dictTr: 0, countedBulk: false };
      fieldStats.set(el, st);
      textTargets.add(el);
    }
    return st;
  }
  document.addEventListener('focusin', function (e) {
    if (isTextBox(e.target)) {
      lastTextFocusTs = performance.now();
      getFieldStat(e.target);
    }
  }, true);
  document.addEventListener('keydown', function (e) {
    if (isTextBox(e.target) && !e.ctrlKey && !e.metaKey && !e.altKey) {
      state.keydownTotal = (state.keydownTotal || 0) + 1;
      getFieldStat(e.target).kd += 1;
    }
    if (!e.ctrlKey && !e.metaKey && !e.altKey && e.key && e.key.length === 1) {
      state.keydownPrintable = (state.keydownPrintable || 0) + 1;
    }
  }, true);
  document.addEventListener('compositionupdate', function () {
    state.compUpdates += 1;
  });
  document.addEventListener('paste', function () {
    state.pasteCount += 1;
  });
  document.addEventListener('input', function (e) {
    var t = e.target;
    if (!isTextBox(t)) return;
    state.inputEvents = (state.inputEvents || 0) + 1;
    var fs = getFieldStat(t);
    fs.inp += 1;
    var it = e.inputType || '';
    if (it === 'insertFromPaste') {
      state.pasteCount += 1;
      return;
    }
    if (it === 'insertDictationResult') {
      if (e.isTrusted) {
        state.dictationChunks = (state.dictationChunks || 0) + 1;
        fs.dictTr += 1;
      } else {
        state.programmaticInserts = (state.programmaticInserts || 0) + 1;
      }
      return;
    }
    var sinceFocus = lastTextFocusTs > 0 ? (performance.now() - lastTextFocusTs) : 9999;
    var data = typeof e.data === 'string' ? e.data : '';
    var hMatches = data.match(/[가-힣]/g);
    var hLen = hMatches ? hMatches.length : 0;
    if (hLen > 0) {
      if (e.isTrusted && hLen >= 2 && hLen < 15 && sinceFocus >= 350 && state.pasteCount === 0 && (state.keydownPrintable || 0) === 0) {
        state.dictationChunks = (state.dictationChunks || 0) + 1;
      } else if (state.compUpdates === 0 && (!e.isTrusted || hLen < 2 || sinceFocus < 250 || hLen >= 15)) {
        state.programmaticInserts = (state.programmaticInserts || 0) + 1;
      }
    } else if (e.data == null && it !== 'deleteContentBackward' && it !== 'deleteContentForward' && state.compUpdates === 0 && state.dictationChunks === 0) {
      if (/[가-힣]/.test(String(t.value || ''))) {
        state.programmaticInserts = (state.programmaticInserts || 0) + 1;
      }
    }
  }, true);

  function commitPageAndWriteEmbedded() {
    if (flushedForPage) return;
    flushedForPage = true;
    var dur = Math.max(0, Math.round(performance.now() - screenStartPerf));
    state.screens.push(dur);
    textTargets.forEach(function (el) {
      if (el.offsetParent === null) return;
      var fs = fieldStats.get(el);
      var m = String(el.value || '').match(/[가-힣]/g);
      if (fs && !fs.countedBulk && m && m.length >= 6 && fs.inp === 1 && fs.kd <= 2 && !fs.dictTr) {
        fs.countedBulk = true;
        state.bulkNoKdFields = (state.bulkNoKdFields || 0) + 1;
      }
    });
    state.hangulCnt += countPageHangul();
    saveState(state);
    var token = buildSg2Token(state);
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
