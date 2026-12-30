# Voz y tono

## Voz

- Clara, directa y humana; sin tecnicismos innecesarios ni jerga interna.
- Frases cortas, una idea por párrafo, voz activa y verbos concretos.
- En errores: qué pasó y cómo corregirlo, sin culpar al usuario.
- En éxito: resultado + siguiente paso.
- Sin mayúsculas sostenidas en títulos, botones o etiquetas largas; sin signos
  de admiración repetidos.
- El sitio público está en español e inglés; el panel privado y el admin están
  en español. No se mezclan idiomas dentro de una misma pantalla.

## Patrones de texto

| Contexto | Patrón | Ejemplo real |
|---|---|---|
| Botón primario | Verbo + objeto | “Enviar mensaje”, “Guardar cambios”, “Extender sesión” |
| Botón secundario | Salida | “Cancelar”, “Volver”, “Cerrar sesión ahora” |
| Título de página | Qué es | “Nuevo correo”, “Editar firma”, “Acceso privado” |
| Campo obligatorio | Etiqueta visible; ayuda antes o debajo del campo | “Para”, “Asunto”, “Mensaje” |
| Error de campo | Qué pasó + cómo corregir | “Correo inválido: ada@example” / “El fin debe ser posterior al inicio.” |
| Error de sistema | Disculpa breve + acción | “No se pudo enviar el mensaje. Inténtalo de nuevo o escríbeme por WhatsApp.” |
| Estado vacío | Por qué está vacío + cómo empezar | “No hay borradores guardados. Lo que escribas en el compositor se guarda aquí automáticamente.” |
| Confirmación destructiva | Título + consecuencia + verbo | “¿Eliminar la tarea «Llamar»?” · “Se eliminará y no se podrá recuperar.” · “Eliminar tarea” |
| Acción reversible | Explicar que no se borra | “¿Ocultar este correo de la papelera? No se elimina y podrás reactivarlo desde el admin.” |
| Éxito | Resultado + siguiente paso | “Correo enviado.” → redirección a la bandeja o al hilo |
| Sesión | Anticipar y dar control | “Tu sesión está por cerrarse por inactividad.” · “Extender sesión” / “Cerrar sesión ahora” |
| Bloqueo de acceso | Sin revelar si el usuario existe | “Usuario o contraseña incorrectos.” |
| Aviso de sin permisos | Explicar y dar salida | “Este panel está reservado para el superusuario.” |

## Términos consistentes

| Concepto | Término único |
|---|---|
| Carpeta de correo | **Papelera**, **Borradores**, **Recibidos**, **Enviados**, **Archivo**, **Spam** |
| Acción no destructiva | **Ocultar** (y **Reactivar** en admin) |
| Eliminación definitiva de borrador | **Descartar** |
| Mensaje que pide recibo | **Solicitar confirmación de lectura** |
| Firma al final | **Incluir firma al final del correo** |
| Panel privado | **Panel privado**; acceso desde cabecera: **Acceso** |

## Mensajes críticos

- **Sesión expirada:** «Tu sesión se cerró automáticamente por inactividad.
  Vuelve a entrar para continuar.»
- **Aviso previo:** «Tu sesión está por cerrarse por inactividad.» con botón
  **Extender sesión** y enlace **Cerrar sesión ahora**.
- **Confirmación destructiva:** título con la acción, consecuencia en el cuerpo
  y botón primario con verbo (nunca “Aceptar”).
- **Ocultar:** dejar claro que no se elimina y que se puede reactivar desde el
  admin; tras ocultar, el aviso de la carpeta enlaza al admin.
- **Error de red en compositor:** conservar el borrador local, mostrar el error
  y permitir reintentar sin perder texto ni adjuntos.

## Fechas, números e idioma

- Fechas y horas en `America/Bogota` para el panel; horas de cuota en UTC
  explicadas como “Hoy (día de cuota UTC)” / “Hoy (UTC)”.
- Números con `tabular-nums` en tablas, contadores y cuota.
- El contenido dinámico público usa campos `_en` con respaldo en español.
- Los textos de interfaz traducibles viven en `locale/en/LC_MESSAGES/django.po`;
  el panel privado permanece en español.
