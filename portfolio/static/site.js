(function () {
  "use strict";

  var motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  var canViewTransition = typeof document.startViewTransition === "function";

  function motionAllowed() {
    return !motionQuery.matches;
  }

  function syncLangLink(url) {
    var langLink = document.querySelector(".lang-link");
    if (!langLink) return;
    try {
      var langUrl = new URL(langLink.getAttribute("href"), window.location.origin);
      langUrl.search = url.search;
      langLink.setAttribute("href", langUrl.pathname + langUrl.search + langUrl.hash);
    } catch (e) {}
  }

  function updateUrlParam(name, value) {
    try {
      var url = new URL(window.location.href);
      if (value) url.searchParams.set(name, value);
      else url.searchParams.delete(name);
      window.history.replaceState(null, "", url.pathname + url.search + url.hash);
      syncLangLink(url);
    } catch (e) {}
  }

  function pushVideoParam(slug) {
    try {
      var url = new URL(window.location.href);
      if (slug) url.searchParams.set("v", slug);
      else url.searchParams.delete("v");
      window.history.pushState({ video: slug }, "", url.pathname + url.search + url.hash);
      syncLangLink(url);
    } catch (e) {}
  }

  /* Miniaturas de YouTube: si no cargan, queda el marco con el botón de play. */
  document.addEventListener(
    "error",
    function (event) {
      var target = event.target;
      if (target && target.matches && target.matches("img[data-video-thumb]")) {
        target.hidden = true;
      }
    },
    true
  );

  /* Mantiene el foco por encima del dock fijo al tabular o tocar controles. */
  function initFocusClearance() {
    var dock = document.querySelector("[data-section-dock]");
    if (!dock) return;

    document.addEventListener("focusin", function (event) {
      var target = event.target;
      if (!target || !target.getBoundingClientRect || dock.contains(target)) return;
      if (typeof target.scrollIntoView !== "function") return;
      var rect = target.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      var dockRect = dock.getBoundingClientRect();
      if (rect.bottom > dockRect.top - 12 || rect.top >= dockRect.bottom) {
        target.scrollIntoView({ block: "nearest", inline: "nearest" });
      }
    });
  }

  /* Botón de tema: compresión breve al pulsar (Toggle Squash). */
  function initToggleSquash() {
    var buttons = document.querySelectorAll("[data-theme-toggle]");
    if (!buttons.length) return;

    Array.prototype.forEach.call(buttons, function (button) {
      var timer = 0;
      button.addEventListener("click", function () {
        if (!motionAllowed()) return;
        window.clearTimeout(timer);
        button.classList.remove("is-squashing");
        void button.offsetWidth;
        button.classList.add("is-squashing");
        timer = window.setTimeout(function () {
          button.classList.remove("is-squashing");
        }, 260);
      });
    });
  }

  /* Botones CTA: atracción magnética muy leve, solo con puntero fino. */
  function initMagneticButtons() {
    var buttons = Array.prototype.slice.call(
      document.querySelectorAll("[data-magnetic]")
    );
    if (!buttons.length) return;

    var finePointer = window.matchMedia("(hover: hover) and (pointer: fine)");
    var maxX = 5;
    var maxY = 3;
    var items = buttons.map(function (button) {
      return { button: button, rect: null, frame: 0, x: 0, y: 0 };
    });

    function reset(item) {
      if (item.frame) {
        window.cancelAnimationFrame(item.frame);
        item.frame = 0;
      }
      item.rect = null;
      item.x = 0;
      item.y = 0;
      item.button.style.removeProperty("--magnetic-x");
      item.button.style.removeProperty("--magnetic-y");
    }

    function resetAll() {
      items.forEach(reset);
    }

    items.forEach(function (item) {
      var button = item.button;

      function apply() {
        item.frame = 0;
        button.style.setProperty("--magnetic-x", item.x.toFixed(2) + "px");
        button.style.setProperty("--magnetic-y", item.y.toFixed(2) + "px");
      }

      button.addEventListener("pointerenter", function (event) {
        if (
          event.pointerType !== "mouse" ||
          !motionAllowed() ||
          !finePointer.matches
        ) {
          return;
        }
        item.rect = button.getBoundingClientRect();
      });
      button.addEventListener("pointermove", function (event) {
        if (
          event.pointerType !== "mouse" ||
          !motionAllowed() ||
          !finePointer.matches
        ) {
          return;
        }
        if (!item.rect) item.rect = button.getBoundingClientRect();
        var rect = item.rect;
        var relX =
          (event.clientX - (rect.left + rect.width / 2)) / (rect.width / 2);
        var relY =
          (event.clientY - (rect.top + rect.height / 2)) / (rect.height / 2);
        item.x = Math.max(-1, Math.min(1, relX)) * maxX;
        item.y = Math.max(-1, Math.min(1, relY)) * maxY;
        if (!item.frame) item.frame = window.requestAnimationFrame(apply);
      });
      button.addEventListener("pointerleave", function () {
        reset(item);
      });
      button.addEventListener("pointercancel", function () {
        reset(item);
      });
      button.addEventListener("blur", function () {
        reset(item);
      });
    });

    finePointer.addEventListener("change", resetAll);
    motionQuery.addEventListener("change", function () {
      if (!motionAllowed()) resetAll();
    });
  }

  /* Imágenes lazy: fondo tonal y aparición suave al terminar la carga. */
  function initImageHandoff() {
    var images = document.querySelectorAll("img[data-image-handoff]");
    Array.prototype.forEach.call(images, function (image) {
      if (image.complete) {
        image.classList.add("is-loaded");
        return;
      }
      image.classList.add("is-loading");
      var finish = function () {
        image.classList.remove("is-loading");
        image.classList.add("is-loaded");
      };
      image.addEventListener("load", finish, { once: true });
      image.addEventListener("error", finish, { once: true });
      if (image.complete) finish();
    });
  }

  /* Dock de páginas: magnificación bajo puntero o foco. */
  function initDock() {
    var dock = document.querySelector("[data-section-dock]");
    if (!dock) return;

    var links = Array.prototype.slice.call(dock.querySelectorAll(".dock-item"));
    if (!links.length) return;
    var finePointer = window.matchMedia("(hover: hover) and (pointer: fine)");

    function initMagnify() {
      if (!finePointer.matches) return;
      dock.setAttribute("data-magnify", "true");
      var maxScale = 0.15;
      var rects = [];
      var frame = 0;
      var pendingX = null;

      function measure() {
        rects = links.map(function (item) {
          return item.getBoundingClientRect();
        });
      }

      function reset() {
        links.forEach(function (item) {
          item.style.removeProperty("--dock-scale");
        });
      }

      function applyFromX(clientX) {
        if (!rects.length) measure();
        links.forEach(function (item, index) {
          var rect = rects[index];
          var center = rect.left + rect.width / 2;
          var distance = Math.abs(clientX - center);
          var influence = Math.max(0, 1 - distance / (rect.width + 70));
          item.style.setProperty(
            "--dock-scale",
            (1 + maxScale * influence).toFixed(3)
          );
        });
      }

      function schedule(clientX) {
        pendingX = clientX;
        if (frame) return;
        frame = window.requestAnimationFrame(function () {
          frame = 0;
          if (pendingX === null) return;
          var x = pendingX;
          pendingX = null;
          if (dock.getAttribute("data-tracking") === "true") applyFromX(x);
        });
      }

      function stopTracking() {
        if (frame) {
          window.cancelAnimationFrame(frame);
          frame = 0;
        }
        pendingX = null;
        dock.removeAttribute("data-tracking");
        reset();
      }

      dock.addEventListener("pointerenter", function (event) {
        if (event.pointerType !== "mouse" || !motionAllowed()) return;
        measure();
        dock.setAttribute("data-tracking", "true");
      });
      dock.addEventListener("pointermove", function (event) {
        if (event.pointerType !== "mouse" || !motionAllowed()) return;
        if (dock.getAttribute("data-tracking") !== "true") {
          measure();
          dock.setAttribute("data-tracking", "true");
        }
        schedule(event.clientX);
      });
      dock.addEventListener("pointerleave", stopTracking);
      window.addEventListener("resize", function () {
        if (dock.getAttribute("data-tracking") === "true") measure();
      });
      dock.addEventListener("focusin", function (event) {
        if (!motionAllowed() || !finePointer.matches) return;
        var item = event.target.closest ? event.target.closest(".dock-item") : null;
        if (!item) return;
        var index = links.indexOf(item);
        if (index === -1) return;
        measure();
        var rect = rects[index];
        dock.setAttribute("data-tracking", "true");
        applyFromX(rect.left + rect.width / 2);
      });
      dock.addEventListener("focusout", function () {
        if (dock.contains(document.activeElement)) return;
        stopTracking();
      });

      finePointer.addEventListener("change", function () {
        if (!finePointer.matches) {
          stopTracking();
          dock.removeAttribute("data-magnify");
        } else {
          dock.setAttribute("data-magnify", "true");
        }
      });
      motionQuery.addEventListener("change", function () {
        if (!motionAllowed()) stopTracking();
      });
    }

    initMagnify();
  }

  /* Aprendamos: pestañas por tema con crossfade. */
  function initTopicTabs() {
    var tabs = document.querySelector("[data-topic-tabs]");
    var wrap = document.querySelector("[data-topic-tabs-wrap]");
    var grid = document.querySelector("[data-video-grid]");
    if (!tabs || !grid) return null;

    var buttons = Array.prototype.slice.call(
      tabs.querySelectorAll("[data-topic-filter]")
    );
    var cards = Array.prototype.slice.call(
      grid.querySelectorAll(".video-card")
    );
    var lede = wrap ? wrap.querySelector("[data-topic-lede]") : null;
    var status = wrap ? wrap.querySelector("[data-topic-status]") : null;
    var indicator = tabs.querySelector(".topic-tab-indicator");
    var total = cards.length;

    function moveIndicator(animate) {
      if (!indicator) return;
      var selected =
        buttons.find(function (button) {
          return button.getAttribute("aria-pressed") === "true";
        }) || buttons[0];
      if (!selected || !tabs.offsetParent) return;
      if (!animate) indicator.classList.add("is-instant");
      indicator.style.setProperty("--tab-x", selected.offsetLeft + "px");
      indicator.style.setProperty(
        "--tab-y",
        selected.offsetTop + selected.offsetHeight - 1 + "px"
      );
      indicator.style.setProperty("--tab-w", String(selected.offsetWidth));
      indicator.classList.add("is-positioned");
      if (!animate) {
        void indicator.offsetWidth;
        indicator.classList.remove("is-instant");
      }
    }

    function apply(filter, announce) {
      var selected =
        buttons.find(function (button) {
          return button.getAttribute("data-topic-filter") === filter;
        }) || buttons[0];
      filter = selected.getAttribute("data-topic-filter");
      buttons.forEach(function (button) {
        button.setAttribute(
          "aria-pressed",
          button === selected ? "true" : "false"
        );
      });
      var visible = 0;
      cards.forEach(function (card) {
        var match =
          filter === "all" || card.getAttribute("data-topic") === filter;
        card.hidden = !match;
        if (match) visible += 1;
      });
      if (lede) {
        lede.textContent =
          filter === "all"
            ? ""
            : selected.getAttribute("data-topic-description") || "";
      }
      if (status && announce) {
        var template =
          filter === "all"
            ? tabs.getAttribute("data-status-all")
            : tabs.getAttribute("data-status-topic");
        if (template) {
          status.textContent = template
            .replace("{n}", String(visible))
            .replace("{total}", String(total))
            .replace("{topic}", selected.getAttribute("data-topic-name") || "");
        }
      }
      moveIndicator(announce);
    }

    function setFilter(filter, announce) {
      if (announce && canViewTransition && motionAllowed()) {
        document.startViewTransition(function () {
          apply(filter, announce);
        });
      } else {
        apply(filter, announce);
      }
    }

    buttons.forEach(function (button) {
      button.addEventListener("click", function () {
        if (button.getAttribute("aria-pressed") === "true") return;
        var filter = button.getAttribute("data-topic-filter");
        setFilter(filter, true);
        updateUrlParam("tema", filter === "all" ? "" : filter);
        updateUrlParam("v", "");
      });
    });

    tabs.setAttribute("data-ready", "true");
    if (wrap) wrap.setAttribute("data-ready", "true");

    var params = new URLSearchParams(window.location.search);
    var initial = params.get("tema");
    if (
      initial &&
      buttons.some(function (button) {
        return button.getAttribute("data-topic-filter") === initial;
      })
    ) {
      apply(initial, false);
    }

    moveIndicator(false);

    var resizeFrame = 0;
    window.addEventListener("resize", function () {
      if (resizeFrame) return;
      resizeFrame = window.requestAnimationFrame(function () {
        resizeFrame = 0;
        moveIndicator(false);
      });
    });
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(function () {
        moveIndicator(false);
      });
    }

    return {
      select: function (filter) {
        apply(filter, false);
      },
    };
  }

  /* Aprendamos: reproductor en diálogo nativo con elemento compartido. */
  function initVideoDialog(tabsController) {
    var dialog = document.getElementById("video-dialog");
    if (!dialog || typeof dialog.showModal !== "function") return;

    var titleEl = dialog.querySelector("[data-video-dialog-title]");
    var topicEl = dialog.querySelector("[data-video-dialog-topic]");
    var frameEl = dialog.querySelector("[data-video-dialog-frame]");
    var summaryEl = dialog.querySelector("[data-video-dialog-summary]");
    var watchEl = dialog.querySelector("[data-video-dialog-watch]");
    var lessonEl = dialog.querySelector("[data-video-dialog-lesson]");
    var closeButton = dialog.querySelector("[data-video-dialog-close]");
    var triggers = Array.prototype.slice.call(
      document.querySelectorAll("[data-video-open]")
    );
    var activeTrigger = null;
    var activeSlug = "";
    var historyPushed = false;
    var closedByHistory = false;
    var idPattern = /^[A-Za-z0-9_-]{11}$/;

    function clearNames() {
      [titleEl, frameEl].forEach(function (element) {
        element.style.removeProperty("view-transition-name");
      });
      triggers.forEach(function (trigger) {
        var title = trigger.querySelector(".video-title");
        var frame = trigger.querySelector(".video-frame");
        if (title) title.style.removeProperty("view-transition-name");
        if (frame) frame.style.removeProperty("view-transition-name");
      });
    }

    function fill(trigger, autoplay) {
      var id = trigger.getAttribute("data-video-id") || "";
      var title = trigger.getAttribute("data-video-title") || "";
      var summary = trigger.getAttribute("data-video-summary") || "";
      var topic = trigger.getAttribute("data-video-topic") || "";
      var watch = trigger.getAttribute("data-video-watch") || "";
      var lesson = trigger.getAttribute("data-video-lesson") || "";
      topicEl.textContent = topic;
      titleEl.textContent = title;
      summaryEl.textContent = summary;
      if (watch) watchEl.setAttribute("href", watch);
      else watchEl.removeAttribute("href");
      if (lessonEl) {
        if (lesson) {
          lessonEl.setAttribute("href", lesson);
          lessonEl.hidden = false;
        } else {
          lessonEl.hidden = true;
        }
      }
      frameEl.textContent = "";
      if (!idPattern.test(id)) return;
      var iframe = document.createElement("iframe");
      iframe.src =
        "https://www.youtube-nocookie.com/embed/" +
        id +
        "?playsinline=1&rel=0&autoplay=" +
        (autoplay ? "1" : "0");
      iframe.title = title;
      iframe.setAttribute(
        "allow",
        "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
      );
      iframe.setAttribute("allowfullscreen", "");
      iframe.setAttribute("referrerpolicy", "strict-origin-when-cross-origin");
      frameEl.appendChild(iframe);
    }

    function focusTitle() {
      if (dialog.open && document.activeElement !== titleEl) {
        titleEl.focus({ preventScroll: true });
      }
    }

    function openVideo(trigger, options) {
      options = options || {};
      var slug = trigger.getAttribute("data-video-open") || "";
      var titleTarget = trigger.querySelector(".video-title");
      var frameTarget = trigger.querySelector(".video-frame");
      var autoplay = options.autoplay !== false;
      var animate =
        options.animate !== false &&
        canViewTransition &&
        motionAllowed() &&
        titleTarget &&
        frameTarget;

      var fromHistory = options.fromHistory === true;
      if (!dialog.open) {
        if (fromHistory) {
          historyPushed = false;
        } else if (new URLSearchParams(window.location.search).get("v") === slug) {
          historyPushed = false;
        } else {
          pushVideoParam(slug);
          historyPushed = true;
        }
      }

      activeTrigger = trigger;
      activeSlug = slug;

      if (animate) {
        var titleName = "vt-video-title";
        var frameName = "vt-video-frame";
        titleTarget.style.viewTransitionName = titleName;
        frameTarget.style.viewTransitionName = frameName;
        var transition = document.startViewTransition(function () {
          titleTarget.style.removeProperty("view-transition-name");
          frameTarget.style.removeProperty("view-transition-name");
          titleEl.style.viewTransitionName = titleName;
          frameEl.style.viewTransitionName = frameName;
          fill(trigger, autoplay);
          if (!dialog.open) dialog.showModal();
        });
        transition.finished.finally(function () {
          clearNames();
          focusTitle();
        });
      } else {
        fill(trigger, autoplay);
        if (!dialog.open) dialog.showModal();
        focusTitle();
      }
    }

    triggers.forEach(function (trigger) {
      trigger.addEventListener("click", function (event) {
        if (
          event.metaKey ||
          event.ctrlKey ||
          event.shiftKey ||
          event.altKey ||
          event.button !== 0
        ) {
          return;
        }
        event.preventDefault();
        openVideo(trigger, { autoplay: true, animate: true });
      });
    });

    if (closeButton) {
      closeButton.addEventListener("click", function () {
        dialog.close();
      });
    }

    dialog.addEventListener("close", function () {
      var fromHistory = closedByHistory;
      closedByHistory = false;
      var shouldRewind = historyPushed;
      historyPushed = false;
      clearNames();
      frameEl.textContent = "";
      if (activeSlug) {
        if (fromHistory) {
          /* La URL ya cambió por atrás/adelante. */
        } else if (shouldRewind) {
          /* Deshace la entrada que empujó openVideo; popstate no reabre. */
          window.history.back();
        } else {
          updateUrlParam("v", "");
        }
      }
      if (
        activeTrigger &&
        document.body.contains(activeTrigger) &&
        !activeTrigger.hidden &&
        !activeTrigger.closest("[hidden]")
      ) {
        activeTrigger.focus({ preventScroll: true });
      }
      activeTrigger = null;
      activeSlug = "";
    });

    window.addEventListener("popstate", function () {
      var params = new URLSearchParams(window.location.search);
      var slug = params.get("v");
      var match = slug
        ? triggers.find(function (trigger) {
            return trigger.getAttribute("data-video-open") === slug;
          })
        : null;
      if (match) {
        if (!dialog.open) {
          openVideo(match, {
            autoplay: false,
            animate: false,
            fromHistory: true,
          });
        }
      } else if (dialog.open) {
        closedByHistory = true;
        dialog.close();
      }
    });

    /* Cierre al pulsar fuera en navegadores sin closedby="any". */
    if (!("closedBy" in HTMLDialogElement.prototype)) {
      var pressedOutside = false;
      var isOutside = function (event) {
        var rect = dialog.getBoundingClientRect();
        return (
          event.clientX < rect.left ||
          event.clientX > rect.right ||
          event.clientY < rect.top ||
          event.clientY > rect.bottom
        );
      };
      dialog.addEventListener("pointerdown", function (event) {
        pressedOutside = isOutside(event);
      });
      dialog.addEventListener("pointerup", function (event) {
        if (pressedOutside && isOutside(event)) dialog.close();
        pressedOutside = false;
      });
    }

    var params = new URLSearchParams(window.location.search);
    var initialSlug = params.get("v");
    if (initialSlug) {
      var match = triggers.find(function (trigger) {
        return trigger.getAttribute("data-video-open") === initialSlug;
      });
      if (match) {
        var card = match.closest(".video-card");
        if (card && card.hidden && tabsController) {
          tabsController.select("all");
          updateUrlParam("tema", "");
        }
        openVideo(match, {
          autoplay: false,
          animate: false,
          fromHistory: true,
        });
      }
    }
  }

  /* Aprendamos: video de la clase cargado solo al pulsar play. */
  function initLessonVideo() {
    var wrap = document.querySelector("[data-lesson-video]");
    if (!wrap) return;
    var link = wrap.querySelector("[data-lesson-play]");
    var id = wrap.getAttribute("data-video-id") || "";
    if (!link || !/^[A-Za-z0-9_-]{11}$/.test(id)) return;

    link.addEventListener("click", function (event) {
      if (
        event.metaKey ||
        event.ctrlKey ||
        event.shiftKey ||
        event.altKey ||
        event.button !== 0
      ) {
        return;
      }
      event.preventDefault();
      var iframe = document.createElement("iframe");
      iframe.src =
        "https://www.youtube-nocookie.com/embed/" +
        id +
        "?playsinline=1&rel=0&autoplay=1";
      iframe.title = wrap.getAttribute("data-video-title") || "Video";
      iframe.setAttribute(
        "allow",
        "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
      );
      iframe.setAttribute("allowfullscreen", "");
      iframe.setAttribute("referrerpolicy", "strict-origin-when-cross-origin");
      wrap.textContent = "";
      wrap.appendChild(iframe);
      iframe.focus();
    });
  }

  /* Aprendamos: editor de práctica, guardado local, descarga y Python (Pyodide). */
  var PYODIDE_VERSION = "v314.0.8";
  var PYODIDE_BASE =
    "https://cdn.jsdelivr.net/pyodide/" + PYODIDE_VERSION + "/full/";
  var pyodidePromise = null;
  var pyodideOutput = null;

  function ensurePyodide() {
    if (pyodidePromise) return pyodidePromise;
    pyodidePromise = new Promise(function (resolve, reject) {
      function boot() {
        if (typeof window.loadPyodide !== "function") {
          reject(new Error("loadPyodide unavailable"));
          return;
        }
        window
          .loadPyodide({ indexURL: PYODIDE_BASE })
          .then(function (pyodide) {
            pyodide.setStdout({
              batched: function (line) {
                if (pyodideOutput) pyodideOutput(line);
              },
            });
            pyodide.setStderr({
              batched: function (line) {
                if (pyodideOutput) pyodideOutput(line);
              },
            });
            resolve(pyodide);
          })
          .catch(reject);
      }

      if (typeof window.loadPyodide === "function") {
        boot();
        return;
      }
      var script = document.createElement("script");
      script.src = PYODIDE_BASE + "pyodide.js";
      script.async = true;
      script.onload = boot;
      script.onerror = function () {
        reject(new Error("Pyodide script failed"));
      };
      document.head.appendChild(script);
    }).catch(function (error) {
      pyodidePromise = null;
      throw error;
    });
    return pyodidePromise;
  }

  function initPracticeEditor() {
    var root = document.querySelector("[data-practice]");
    if (!root) return;
    var textarea = root.querySelector("[data-practice-code]");
    if (!textarea) return;

    var actions = root.querySelector("[data-practice-actions]");
    var runButton = root.querySelector("[data-practice-run]");
    var copyButton = root.querySelector("[data-practice-copy]");
    var downloadButton = root.querySelector("[data-practice-download]");
    var resetButton = root.querySelector("[data-practice-reset]");
    var output = root.querySelector("[data-practice-output]");
    var result = root.querySelector("[data-practice-result]");
    var status = root.querySelector("[data-practice-status]");
    var starter = textarea.defaultValue;
    var filename = root.getAttribute("data-filename") || "main.py";
    var slug = root.getAttribute("data-lesson-slug") || "clase";
    var storageKey = "aprendamos:practice:" + slug;

    if (actions) actions.hidden = false;

    function message(key, fallback) {
      return root.getAttribute("data-msg-" + key) || fallback;
    }

    function setStatus(text) {
      if (status) status.textContent = text;
    }

    function persist() {
      try {
        window.localStorage.setItem(storageKey, textarea.value);
      } catch (e) {}
    }

    try {
      var saved = window.localStorage.getItem(storageKey);
      if (saved !== null) textarea.value = saved;
    } catch (e) {}

    textarea.addEventListener("input", persist);

    if (copyButton) {
      copyButton.addEventListener("click", function () {
        var done = function () {
          setStatus(message("copied", "Código copiado."));
        };
        var fallback = function () {
          textarea.select();
          try {
            document.execCommand("copy");
            done();
          } catch (e) {}
        };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(textarea.value).then(done).catch(fallback);
        } else {
          fallback();
        }
      });
    }

    if (downloadButton) {
      downloadButton.addEventListener("click", function () {
        var blob = new Blob([textarea.value], {
          type: "text/plain;charset=utf-8",
        });
        var url = URL.createObjectURL(blob);
        var link = document.createElement("a");
        link.href = url;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        link.remove();
        window.setTimeout(function () {
          URL.revokeObjectURL(url);
        }, 1000);
        setStatus(message("downloaded", "Archivo descargado."));
      });
    }

    if (resetButton) {
      resetButton.addEventListener("click", function () {
        textarea.value = starter;
        persist();
        if (output) output.hidden = true;
        if (result) result.textContent = "";
        setStatus(message("reset", "Código restablecido."));
        textarea.focus();
      });
    }

    if (runButton && output && result) {
      var running = false;
      var runLabel = root.getAttribute("data-label-run") || "Ejecutar";
      runButton.addEventListener("click", function () {
        if (running) return;
        running = true;
        runButton.disabled = true;
        var lines = [];
        var loaded = false;
        var append = function (text) {
          lines.push(String(text));
          result.textContent = lines.join("\n").slice(0, 12000);
        };

        output.hidden = false;
        result.textContent = "";
        runButton.textContent =
          root.getAttribute("data-label-loading") || "Cargando Python…";
        setStatus(runButton.textContent);
        pyodideOutput = append;

        ensurePyodide()
          .then(function (pyodide) {
            loaded = true;
            runButton.textContent =
              root.getAttribute("data-label-running") || "Ejecutando…";
            setStatus(runButton.textContent);
            return pyodide.runPythonAsync(textarea.value);
          })
          .then(function () {
            if (!lines.length) {
              result.textContent = message(
                "empty",
                "El programa no imprimió nada."
              );
            }
            setStatus("");
          })
          .catch(function (error) {
            if (!loaded) {
              result.textContent = message(
                "load-error",
                "No se pudo cargar Python. Revisa tu conexión e inténtalo de nuevo."
              );
            } else {
              var detail = error && error.message ? error.message : String(error);
              result.textContent = lines.length
                ? lines.join("\n") + "\n" + detail
                : detail;
            }
            setStatus("");
          })
          .then(function () {
            pyodideOutput = null;
            running = false;
            runButton.disabled = false;
            runButton.textContent = runLabel;
          });
      });
    }
  }

  /* Enlaces antiguos de una sola página (/#perfil, /#contacto...) a su página. */
  function redirectLegacyHash() {
    var map = {
      "#perfil": "perfil/",
      "#docencia": "docencia/",
      "#trayectoria": "trayectoria/",
      "#proyectos": "proyectos/",
      "#aprendamos": "aprendamos/",
      "#contacto": "contacto/",
    };
    var target = map[window.location.hash];
    if (!target) return;
    if (window.location.pathname === "/") {
      window.location.replace("/" + target);
    } else if (window.location.pathname === "/en/") {
      window.location.replace("/en/" + target);
    }
  }

  redirectLegacyHash();
  initFocusClearance();
  initToggleSquash();
  initMagneticButtons();
  initImageHandoff();
  initDock();
  var tabsController = initTopicTabs();
  initVideoDialog(tabsController);
  initLessonVideo();
  initPracticeEditor();
})();
