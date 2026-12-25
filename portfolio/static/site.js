(function () {
  "use strict";

  var motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  var canViewTransition = typeof document.startViewTransition === "function";

  function motionAllowed() {
    return !motionQuery.matches;
  }

  function updateUrlParam(name, value) {
    try {
      var url = new URL(window.location.href);
      if (value) url.searchParams.set(name, value);
      else url.searchParams.delete(name);
      window.history.replaceState(null, "", url.pathname + url.search + url.hash);
      var langLink = document.querySelector(".lang-link");
      if (langLink) {
        var langUrl = new URL(langLink.getAttribute("href"), window.location.origin);
        langUrl.search = url.search;
        langLink.setAttribute("href", langUrl.pathname + langUrl.search + langUrl.hash);
      }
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

  /* Dock: magnificación, scroll suave y sección activa. */
  function initDock() {
    var dock = document.querySelector("[data-section-dock]");
    if (!dock) return;

    var links = Array.prototype.slice.call(dock.querySelectorAll("[data-dock-link]"));
    var sections = links
      .map(function (link) {
        return document.getElementById(link.getAttribute("data-dock-link"));
      })
      .filter(Boolean);
    if (!sections.length) return;

    var finePointer = window.matchMedia("(hover: hover) and (pointer: fine)");
    var currentId = "";

    function setCurrent(id) {
      if (id === currentId) return;
      currentId = id;
      links.forEach(function (link) {
        if (link.getAttribute("data-dock-link") === id) {
          link.setAttribute("aria-current", "location");
        } else {
          link.removeAttribute("aria-current");
        }
      });
    }

    function updateActive() {
      var line = window.scrollY + window.innerHeight * 0.35;
      var current = sections[0];
      for (var i = 0; i < sections.length; i++) {
        var top = sections[i].getBoundingClientRect().top + window.scrollY;
        if (top <= line) current = sections[i];
      }
      if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 2) {
        current = sections[sections.length - 1];
      }
      setCurrent(current.id);
    }

    links.forEach(function (link) {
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
        var id = link.getAttribute("data-dock-link");
        var section = document.getElementById(id);
        if (!section) return;
        event.preventDefault();
        var behavior = motionAllowed() ? "smooth" : "auto";
        if (id === "inicio") {
          window.scrollTo({ top: 0, behavior: behavior });
        } else {
          section.scrollIntoView({ behavior: behavior, block: "start" });
        }
        if (window.history && window.history.pushState) {
          window.history.pushState(null, "", "#" + id);
        }
        setCurrent(id);
      });
    });

    var ticking = false;
    function onScroll() {
      if (ticking) return;
      ticking = true;
      window.requestAnimationFrame(function () {
        ticking = false;
        updateActive();
      });
    }
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    window.addEventListener("hashchange", updateActive);
    updateActive();

    function initMagnify() {
      if (!finePointer.matches) return;
      dock.setAttribute("data-magnify", "true");
      var maxScale = 0.15;

      function reset() {
        links.forEach(function (item) {
          item.style.removeProperty("--dock-scale");
        });
      }

      function applyFromX(clientX) {
        var rects = links.map(function (item) {
          return item.getBoundingClientRect();
        });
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

      dock.addEventListener("pointerenter", function (event) {
        if (event.pointerType !== "mouse" || !motionAllowed()) return;
        dock.setAttribute("data-tracking", "true");
      });
      dock.addEventListener("pointermove", function (event) {
        if (event.pointerType !== "mouse" || !motionAllowed()) return;
        applyFromX(event.clientX);
      });
      dock.addEventListener("pointerleave", function () {
        dock.removeAttribute("data-tracking");
        reset();
      });
      dock.addEventListener("focusin", function (event) {
        if (!motionAllowed() || !finePointer.matches) return;
        var item = event.target.closest ? event.target.closest(".dock-item") : null;
        if (!item) return;
        var index = links.indexOf(item);
        if (index === -1) return;
        var rect = item.getBoundingClientRect();
        dock.setAttribute("data-tracking", "true");
        applyFromX(rect.left + rect.width / 2);
      });
      dock.addEventListener("focusout", function () {
        if (dock.contains(document.activeElement)) return;
        dock.removeAttribute("data-tracking");
        reset();
      });

      finePointer.addEventListener("change", function () {
        if (!finePointer.matches) {
          dock.removeAttribute("data-magnify");
          dock.removeAttribute("data-tracking");
          reset();
        } else {
          dock.setAttribute("data-magnify", "true");
        }
      });
      motionQuery.addEventListener("change", function () {
        if (!motionAllowed()) {
          reset();
          dock.removeAttribute("data-tracking");
        }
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
    var total = cards.length;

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
    var closeButton = dialog.querySelector("[data-video-dialog-close]");
    var triggers = Array.prototype.slice.call(
      document.querySelectorAll("[data-video-open]")
    );
    var activeTrigger = null;
    var activeSlug = "";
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
      topicEl.textContent = topic;
      titleEl.textContent = title;
      summaryEl.textContent = summary;
      if (watch) watchEl.setAttribute("href", watch);
      else watchEl.removeAttribute("href");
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

      activeTrigger = trigger;
      activeSlug = slug;
      updateUrlParam("v", slug);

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
      clearNames();
      frameEl.textContent = "";
      if (activeSlug) updateUrlParam("v", "");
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
        openVideo(match, { autoplay: false, animate: false });
      }
    }
  }

  initDock();
  var tabsController = initTopicTabs();
  initVideoDialog(tabsController);
})();
