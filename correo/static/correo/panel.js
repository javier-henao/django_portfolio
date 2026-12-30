(function () {
  "use strict";

  function $(selector, root) {
    return (root || document).querySelector(selector);
  }

  function $$(selector, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(selector));
  }

  /* Tema claro/oscuro */
  function initTheme() {
    var toggle = $("[data-theme-toggle]");
    if (!toggle) return;
    function sync() {
      var dark = document.documentElement.dataset.theme !== "light";
      toggle.setAttribute(
        "aria-label",
        dark ? "Cambiar a modo claro" : "Cambiar a modo oscuro"
      );
      toggle.setAttribute("title", dark ? "Cambiar a modo claro" : "Cambiar a modo oscuro");
    }
    sync();
    toggle.addEventListener("click", function () {
      var next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
      document.documentElement.dataset.theme = next;
      try {
        localStorage.setItem("theme", next);
      } catch (e) {}
      sync();
    });
  }

  /* Confirmaciones simples para acciones destructivas */
  function initConfirms() {
    document.addEventListener("submit", function (event) {
      var form = event.target;
      if (!form.matches || !form.matches("form[data-confirm]")) return;
      if (!window.confirm(form.getAttribute("data-confirm"))) {
        event.preventDefault();
      }
    });
  }

  /* Imágenes remotas: cargar solo a petición, a través del proxy privado */
  function initRemoteImages() {
    $$("[data-show-images]").forEach(function (button) {
      button.addEventListener("click", function () {
        var card = button.closest(".email-card") || document;
        var body = $("[data-email-body]", card);
        if (!body) return;
        $$("img[data-remote-src]", body).forEach(function (img) {
          var src = img.getAttribute("data-remote-src");
          img.removeAttribute("data-remote-src");
          img.setAttribute("loading", "lazy");
          img.setAttribute("referrerpolicy", "no-referrer");
          img.src = "/panel/correo/imagen/?url=" + encodeURIComponent(src);
        });
        var bar = button.closest(".email-remote-bar");
        if (bar) {
          bar.textContent = "Imágenes cargadas mediante el proxy privado.";
        }
      });
    });
  }

  /* Widget de cuota */
  function fmt(n) {
    return typeof n === "number" ? n.toLocaleString("es-CO") : n;
  }

  function estadoTexto(estado) {
    if (estado === "agotado") {
      return "La cuota está agotada: Resend puede rechazar envíos y recepciones hasta el reinicio. La copia personal y la copia local siguen activas.";
    }
    if (estado === "critico") {
      return "Has usado el 95 % o más de la cuota. Quedan pocos correos.";
    }
    if (estado === "aviso") {
      return "Has usado el 80 % o más de la cuota diaria o mensual.";
    }
    return "";
  }

  function setText(selector, value) {
    $$(selector).forEach(function (el) {
      el.textContent = value;
    });
  }

  function updateQuotaUI(data) {
    if (!data || !data.diaria || !data.mensual) return;
    var d = data.diaria;
    var m = data.mensual;
    setText("[data-quota-daily-used]", fmt(d.usado));
    setText("[data-quota-daily-limit]", fmt(d.limite));
    setText("[data-quota-daily-left]", fmt(d.restante));
    setText("[data-quota-daily-sent]", fmt(d.enviados));
    setText("[data-quota-daily-recv]", fmt(d.recibidos));
    setText("[data-quota-daily-reset]", d.reinicio);
    setText("[data-quota-monthly-used]", fmt(m.usado));
    setText("[data-quota-monthly-limit]", fmt(m.limite));
    setText("[data-quota-monthly-left]", fmt(m.restante));
    setText("[data-quota-monthly-sent]", fmt(m.enviados));
    setText("[data-quota-monthly-recv]", fmt(m.recibidos));
    setText("[data-quota-monthly-avg]", String(m.promedio));
    setText("[data-quota-monthly-proj]", fmt(m.proyeccion));
    setText("[data-quota-estado]", data.estado || "");
    setText("[data-quota-note]", (data.nota || "") + (data.error ? " (" + data.error + ")" : ""));

    var dailyBar = $("[data-quota-daily-bar]");
    if (dailyBar) {
      dailyBar.setAttribute("aria-valuenow", d.usado);
      dailyBar.setAttribute("aria-valuemax", d.limite);
      dailyBar.setAttribute("aria-valuetext", d.usado + " de " + d.limite + " correos usados hoy");
    }
    var monthlyBar = $("[data-quota-monthly-bar]");
    if (monthlyBar) {
      monthlyBar.setAttribute("aria-valuenow", m.usado);
      monthlyBar.setAttribute("aria-valuemax", m.limite);
      monthlyBar.setAttribute("aria-valuetext", m.usado + " de " + m.limite + " correos usados este mes");
    }
    $$("[data-quota-daily-fill]").forEach(function (el) {
      el.style.width = d.porcentaje + "%";
    });
    $$("[data-quota-monthly-fill]").forEach(function (el) {
      el.style.width = m.porcentaje + "%";
    });

    $$("[data-quota-root]").forEach(function (root) {
      var dot = $("[data-quota-dot]", root);
      if (dot) {
        dot.className = "quota-dot quota-dot--" + (data.estado || "ok");
      }
      var warning = $("[data-quota-warning]", root);
      if (warning) {
        var text = estadoTexto(data.estado);
        warning.textContent = text;
        warning.className = "panel-alert panel-alert--" + (data.estado === "agotado" ? "error" : data.estado === "critico" ? "error" : "aviso");
        warning.hidden = !text;
      }
    });
  }

  function initQuota() {
    var buttons = $$("[data-quota-refresh]");
    buttons.forEach(function (button) {
      button.addEventListener("click", function () {
        var original = button.textContent;
        button.disabled = true;
        button.textContent = "Actualizando…";
        fetch("/panel/correo/cuota/?refresh=1", {
          credentials: "same-origin",
          headers: { Accept: "application/json" },
        })
          .then(function (res) {
            if (!res.ok) throw new Error("HTTP " + res.status);
            return res.json();
          })
          .then(function (data) {
            updateQuotaUI(data);
            button.textContent = "Actualizado";
            window.setTimeout(function () {
              button.textContent = original;
              button.disabled = false;
            }, 1200);
          })
          .catch(function () {
            button.textContent = "No se pudo actualizar";
            window.setTimeout(function () {
              button.textContent = original;
              button.disabled = false;
            }, 1800);
          });
      });
    });
  }

  /* Compositor: autosave de borrador y lista de archivos */
  function initCompose() {
    var form = $("[data-compose-form]");
    if (!form) return;
    var autosave = form.getAttribute("data-autosave") === "1";
    var draftInput = $("[data-draft-id]", form);
    var statusEl = $("[data-save-status]", form);
    var fileInput = $("[data-file-input]", form);
    var fileList = $("[data-file-list]", form);
    var timer = null;
    var saving = false;
    var dirty = false;
    var submitIntent = false;

    function csrfToken() {
      var input = form.querySelector('input[name="csrfmiddlewaretoken"]');
      return input ? input.value : "";
    }

    function setStatus(text) {
      if (statusEl) statusEl.textContent = text;
    }

    function refreshFileList() {
      if (!fileInput || !fileList) return;
      var files = Array.prototype.slice.call(fileInput.files || []);
      if (!files.length) {
        fileList.textContent = "";
        return;
      }
      var total = files.reduce(function (sum, f) {
        return sum + (f.size || 0);
      }, 0);
      fileList.textContent =
        "Seleccionados: " +
        files.map(function (f) { return f.name; }).join(", ") +
        " (" + (total / (1024 * 1024)).toFixed(1) + " MB).";
    }

    function hasBody() {
      var html = $("[data-editor-html]", form);
      var text = $("[data-editor-text]", form);
      return Boolean((html && html.value.trim()) || (text && text.value.trim()));
    }

    /* Validación de destinatarios con el mismo formato que el servidor */
    var EMAIL_RE = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$/;
    var modo = form.getAttribute("data-modo") || "nuevo";
    var submitButton = $("[data-send-button]", form);
    var sendHint = $("[data-send-hint]", form);
    var addressInputs = $$("[data-address-input]", form);
    var touched = {};

    function evaluateAddress(input, showEmptyError) {
      var name = input.getAttribute("data-address-input");
      var value = input.value.trim();
      var required = name === "to" && modo !== "responder";
      var valid = true;
      var message = "";
      if (!value) {
        if (required) {
          valid = false;
          message = "Escribe al menos un destinatario.";
        }
      } else {
        var chunks = value.split(/[;,]/).map(function (s) { return s.trim(); }).filter(Boolean);
        for (var i = 0; i < chunks.length; i++) {
          var chunk = chunks[i];
          var addr = chunk;
          var m = chunk.match(/^(.*)<([^<>]+)>$/);
          if (m) {
            if (/[<>]/.test(m[1].trim())) { valid = false; message = "Correo inválido: «" + chunk + "». Ejemplo: nombre@dominio.com"; break; }
            addr = m[2].trim();
          } else if (/[<>]/.test(chunk)) {
            valid = false; message = "Correo inválido: «" + chunk + "». Ejemplo: nombre@dominio.com"; break;
          }
          if (!EMAIL_RE.test(addr)) {
            valid = false; message = "Correo inválido: «" + chunk + "». Ejemplo: nombre@dominio.com"; break;
          }
        }
      }
      var shouldShow = Boolean(message) && (value !== "" || showEmptyError || touched[name]);
      return { valid: valid, message: message, shouldShow: shouldShow };
    }

    function refreshAddressUI(showEmptyError) {
      var allValid = true;
      addressInputs.forEach(function (input) {
        var name = input.getAttribute("data-address-input");
        var result = evaluateAddress(input, showEmptyError);
        if (!result.valid) allValid = false;
        var errorEl = form.querySelector('[data-address-error="' + name + '"]');
        if (errorEl) {
          errorEl.textContent = result.shouldShow ? result.message : "";
          errorEl.hidden = !result.shouldShow;
        }
        input.setAttribute("aria-invalid", result.shouldShow ? "true" : "false");
      });
      return allValid;
    }

    function updateSendState() {
      var validAddr = refreshAddressUI(false);
      var bodyOk = hasBody();
      if (submitButton) {
        if (!validAddr || !bodyOk) submitButton.setAttribute("disabled", "");
        else submitButton.removeAttribute("disabled");
      }
      if (sendHint) {
        if (!validAddr) {
          var toInput = form.querySelector('[data-address-input="to"]');
          var emptyRequired = toInput && modo !== "responder" && !toInput.value.trim() && !touched.to;
          sendHint.textContent = emptyRequired
            ? "Escribe un destinatario válido para poder enviar."
            : "Corrige los destinatarios para poder enviar.";
        } else if (!bodyOk) {
          sendHint.textContent = "Escribe el mensaje para poder enviar.";
        } else {
          sendHint.textContent = "";
        }
      }
    }

    addressInputs.forEach(function (input) {
      var name = input.getAttribute("data-address-input");
      input.addEventListener("input", updateSendState);
      input.addEventListener("blur", function () {
        touched[name] = true;
        updateSendState();
      });
    });

    function hasDraftContent() {
      if (hasBody()) return true;
      if (draftInput && draftInput.value) return true;
      var names = ["to", "cc", "bcc", "subject"];
      for (var i = 0; i < names.length; i++) {
        var field = form.elements[names[i]];
        if (field && String(field.value || "").trim()) return true;
      }
      if (fileInput && fileInput.files && fileInput.files.length) return true;
      if (form.querySelector('input[name="cv_es"]:checked, input[name="cv_en"]:checked, input[name="solicitar_lectura"]:checked')) return true;
      return false;
    }

    function renderDraftAttachments(items) {
      var container = $("[data-draft-attachments]", form);
      if (!container) return;
      container.innerHTML = "";
      if (!items || !items.length) {
        container.hidden = true;
        return;
      }
      container.hidden = false;
      var title = document.createElement("p");
      title.className = "panel-label";
      title.textContent = "Adjuntos guardados en el borrador";
      container.appendChild(title);
      var list = document.createElement("ul");
      list.className = "attachment-list";
      items.forEach(function (item) {
        var li = document.createElement("li");
        li.className = "attachment-item";
        var nombre = document.createElement("span");
        nombre.className = "attachment-name";
        nombre.textContent = item.nombre;
        var tamano = document.createElement("span");
        tamano.className = "panel-muted";
        tamano.textContent = item.tamano || "";
        var label = document.createElement("label");
        label.className = "panel-check";
        var checkbox = document.createElement("input");
        checkbox.type = "checkbox";
        checkbox.name = "quitar_adjuntos";
        checkbox.value = String(item.id);
        label.appendChild(checkbox);
        label.appendChild(document.createTextNode(" Quitar"));
        li.appendChild(nombre);
        li.appendChild(tamano);
        li.appendChild(label);
        list.appendChild(li);
      });
      container.appendChild(list);
    }

    function scheduleSave() {
      if (!autosave) return;
      dirty = true;
      setStatus("Cambios sin guardar…");
      window.clearTimeout(timer);
      timer = window.setTimeout(saveDraft, 1000);
    }

    function saveDraft(options) {
      options = options || {};
      if (!autosave || saving || submitIntent) return;
      if (!hasDraftContent()) {
        if (!options.keepalive) setStatus("Escribe algo para guardar el borrador.");
        return;
      }
      saving = true;
      var data = new FormData(form);
      data.set("accion", "borrador");
      var headers = {
        "X-Requested-With": "fetch",
        "Accept": "application/json",
      };
      var token = csrfToken();
      if (token) headers["X-CSRFToken"] = token;
      if (!options.keepalive) setStatus("Guardando borrador…");
      fetch(window.location.href, {
        method: "POST",
        body: data,
        headers: headers,
        credentials: "same-origin",
        keepalive: Boolean(options.keepalive),
      })
        .then(function (res) {
          return res.json().catch(function () { return { ok: false, error: "Respuesta inesperada del servidor." }; }).then(function (payload) {
            return { ok: res.ok && payload.ok, payload: payload, status: res.status };
          });
        })
        .then(function (result) {
          saving = false;
          if (!result.ok) {
            if (result.status === 403) {
              setStatus("Sesión expirada: recarga la página para continuar.");
            } else {
              setStatus("No se pudo guardar: " + (result.payload.error || "error desconocido"));
            }
            return;
          }
          if (result.payload.skipped) {
            setStatus("Escribe algo para guardar el borrador.");
            return;
          }
          if (result.payload.draft_id && draftInput) {
            draftInput.value = result.payload.draft_id;
          }
          if (Array.isArray(result.payload.adjuntos)) {
            renderDraftAttachments(result.payload.adjuntos);
            if (fileInput && fileInput.files && fileInput.files.length) {
              try {
                fileInput.value = "";
              } catch (e) {}
              refreshFileList();
            }
          }
          dirty = false;
          var now = new Date();
          var hh = String(now.getHours()).padStart(2, "0");
          var mm = String(now.getMinutes()).padStart(2, "0");
          setStatus("Borrador guardado a las " + hh + ":" + mm + ".");
        })
        .catch(function () {
          saving = false;
          setStatus("No se pudo guardar el borrador (sin conexión).");
        });
    }

    function flushDraft() {
      if (!autosave || submitIntent || !dirty || saving || !hasDraftContent()) return;
      window.clearTimeout(timer);
      dirty = false;
      saveDraft({ keepalive: true });
    }
    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState === "hidden") flushDraft();
    });
    window.addEventListener("pagehide", flushDraft);
    window.addEventListener("beforeunload", flushDraft);

    form.addEventListener("input", function (event) {
      if (event.target.closest && event.target.closest("[data-editor]")) return;
      if (event.target === fileInput) return;
      scheduleSave();
    });
    form.addEventListener("change", function (event) {
      if (event.target === fileInput) {
        refreshFileList();
      }
      scheduleSave();
    });
    form.addEventListener("correo:change", function () {
      updateSendState();
      scheduleSave();
    });
    var saveButton = $("[data-save-draft]", form);
    if (saveButton) {
      saveButton.addEventListener("click", function (event) {
        event.preventDefault();
        window.clearTimeout(timer);
        submitIntent = false;
        saveDraft();
      });
    }
    form.addEventListener("submit", function (event) {
      var submitter = event.submitter;
      var accion = submitter ? submitter.value : "enviar";
      if (accion === "enviar") {
        var valid = refreshAddressUI(true);
        updateSendState();
        if (!valid || !hasBody()) {
          event.preventDefault();
          event.stopImmediatePropagation();
          var firstInvalid = addressInputs.find(function (input) {
            return input.getAttribute("aria-invalid") === "true";
          });
          if (firstInvalid) firstInvalid.focus();
          else {
            var editorEl = form.querySelector(".ProseMirror");
            if (editorEl) editorEl.focus();
          }
          return;
        }
      }
      window.clearTimeout(timer);
      if (accion === "enviar" || accion === "borrador") {
        submitIntent = true;
        if (accion === "enviar") setStatus("Enviando…");
        else setStatus("Guardando borrador…");
      }
      // Si había cambios pendientes y el navegador no los envía, no bloquear:
      // el submit normal lleva los campos actuales del formulario.
      dirty = false;
    });
    if (statusEl && autosave) {
      setStatus("Los cambios se guardan en Borradores automáticamente.");
    }
    refreshFileList();
    updateSendState();
  }

  /* Firma editable con vista previa en vivo */
  function initSignatureDialog() {
    var dialog = $("[data-signature-dialog]");
    if (!dialog) return;
    var form = $("[data-signature-form]", dialog);
    var openBtn = $("[data-signature-edit]");
    var toggle = $("[data-signature-toggle]");
    var preview = $("[data-signature-preview]");
    var previewHtml = $("[data-signature-html]");
    var dialogPreview = $("[data-signature-dialog-preview]", dialog);
    var errorEl = $("[data-signature-error]", dialog);
    var saveBtn = $("[data-signature-save]", dialog);
    var linkRows = $$("[data-signature-link-row]", form);
    var orderStatus = $("[data-signature-order-status]", form);
    var previewTimer = null;

    function showDialog() {
      if (dialogPreview && previewHtml) dialogPreview.innerHTML = previewHtml.innerHTML;
      if (errorEl) {
        errorEl.textContent = "";
        errorEl.hidden = true;
      }
      if (typeof dialog.showModal === "function") {
        if (!dialog.open) dialog.showModal();
      } else {
        dialog.setAttribute("open", "");
      }
    }
    function closeDialog() {
      if (typeof dialog.close === "function") dialog.close();
      else dialog.removeAttribute("open");
    }
    function token() {
      var input = form.querySelector('input[name="csrfmiddlewaretoken"]');
      return input ? input.value : "";
    }
    function postSignature(accion) {
      var data = new FormData(form);
      data.set("accion", accion);
      return fetch(form.getAttribute("action") || "/panel/correo/firma/", {
        method: "POST",
        body: data,
        headers: {
          "X-Requested-With": "fetch",
          "Accept": "application/json",
          "X-CSRFToken": token(),
        },
        credentials: "same-origin",
      }).then(function (res) {
        return res.json().catch(function () {
          return { ok: false, error: "Respuesta inesperada del servidor." };
        }).then(function (payload) {
          return { ok: res.ok && payload.ok, payload: payload };
        });
      });
    }
    function updatePreview() {
      postSignature("preview").then(function (result) {
        if (result.ok && dialogPreview) dialogPreview.innerHTML = result.payload.html || "";
      }).catch(function () {});
    }
    if (toggle && preview) {
      toggle.addEventListener("change", function () {
        preview.hidden = !toggle.checked;
      });
    }
    if (openBtn) openBtn.addEventListener("click", showDialog);
    $$("[data-signature-cancel]", dialog).forEach(function (button) {
      button.addEventListener("click", closeDialog);
    });
    if (typeof dialog.addEventListener === "function") {
      dialog.addEventListener("click", function (event) {
        if (event.target === dialog) closeDialog();
      });
    }
    function moveLink(row, direction) {
      var index = linkRows.indexOf(row);
      var targetIndex = index + (direction === "up" ? -1 : 1);
      if (index < 0 || targetIndex < 0 || targetIndex >= linkRows.length) return;
      var target = linkRows[targetIndex];
      ["_texto", "_url"].forEach(function (suffix) {
        var currentInput = row.querySelector('input[name$="' + suffix + '"]');
        var targetInput = target.querySelector('input[name$="' + suffix + '"]');
        if (!currentInput || !targetInput) return;
        var tmp = currentInput.value;
        currentInput.value = targetInput.value;
        targetInput.value = tmp;
      });
      if (orderStatus) {
        orderStatus.textContent = "Enlace movido a la posición " + (targetIndex + 1) + ".";
      }
      var nextButton = target.querySelector('[data-signature-move="' + direction + '"]');
      if (!nextButton || nextButton.disabled) {
        var otherDirection = direction === "up" ? "down" : "up";
        nextButton = target.querySelector('[data-signature-move="' + otherDirection + '"]');
      }
      if (nextButton && !nextButton.disabled) nextButton.focus();
      window.clearTimeout(previewTimer);
      previewTimer = window.setTimeout(updatePreview, 80);
    }
    $$("[data-signature-move]", form).forEach(function (button) {
      button.addEventListener("click", function () {
        var row = button.closest("[data-signature-link-row]");
        if (row) moveLink(row, button.getAttribute("data-signature-move"));
      });
    });
    form.addEventListener("input", function () {
      if (errorEl) errorEl.hidden = true;
      window.clearTimeout(previewTimer);
      previewTimer = window.setTimeout(updatePreview, 450);
    });
    form.addEventListener("change", function () {
      window.clearTimeout(previewTimer);
      previewTimer = window.setTimeout(updatePreview, 200);
    });
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      if (saveBtn) saveBtn.disabled = true;
      if (errorEl) errorEl.hidden = true;
      postSignature("guardar")
        .then(function (result) {
          if (!result.ok) {
            if (errorEl) {
              errorEl.textContent = result.payload.error || "No se pudo guardar la firma.";
              errorEl.hidden = false;
            }
            return;
          }
          if (previewHtml) previewHtml.innerHTML = result.payload.html || "";
          if (dialogPreview) dialogPreview.innerHTML = result.payload.html || "";
          if (toggle && preview) preview.hidden = !toggle.checked;
          closeDialog();
        })
        .catch(function () {
          if (errorEl) {
            errorEl.textContent = "No se pudo guardar la firma (sin conexión).";
            errorEl.hidden = false;
          }
        })
        .then(function () {
          if (saveBtn) saveBtn.disabled = false;
        });
    });
  }

  /* Cierre automático de sesión tras inactividad */
  function initIdleLogout() {
    var meta = $('meta[name="session-idle-seconds"]');
    var logoutForm = $(".panel-logout");
    if (!meta || !logoutForm) return;
    var seconds = parseInt(meta.getAttribute("content") || "900", 10);
    if (!seconds || seconds < 1) return;
    var idleMs = seconds * 1000;
    var last = Date.now();
    var timer = null;
    function logout() {
      var reason = $("[data-logout-reason]", logoutForm);
      if (reason) reason.value = "inactividad";
      logoutForm.submit();
    }
    function check() {
      var remaining = idleMs - (Date.now() - last);
      if (remaining <= 0) {
        logout();
        return;
      }
      timer = window.setTimeout(check, Math.max(1000, remaining));
    }
    function activity() {
      last = Date.now();
    }
    ["pointerdown", "keydown", "mousemove", "scroll", "touchstart", "input", "change", "click"].forEach(function (evt) {
      document.addEventListener(evt, activity, { passive: true });
    });
    document.addEventListener("visibilitychange", function () {
      if (document.hidden) return;
      if (Date.now() - last >= idleMs) logout();
      else {
        window.clearTimeout(timer);
        check();
      }
    });
    check();
  }

  function initAll() {
    initTheme();
    initConfirms();
    initRemoteImages();
    initQuota();
    initCompose();
    initSignatureDialog();
    initIdleLogout();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initAll);
  } else {
    initAll();
  }
})();
