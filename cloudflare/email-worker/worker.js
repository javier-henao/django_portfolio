/**
 * Worker de Cloudflare Email Routing para contacto@javierhenao.com.
 *
 * 1. Reenvía cada correo entrante a tu correo personal (copia de siempre).
 * 2. Reenvía el mismo correo a la dirección de recepción de Resend Inbox.
 * 3. Envía una copia firmada (HMAC-SHA256) al panel Django para respaldo y
 *    análisis de adjuntos.
 *
 * Variables y secretos (Cloudflare → Workers → Settings → Variables):
 *   RESEND_FORWARD_TO    dirección de recepción que muestra Resend Inbox
 *   PERSONAL_FORWARD_TO  tu correo personal (destino verificado en Email Routing)
 *   MAIL_INBOUND_URL     https://javierhenao.com/panel/correo/webhooks/inbound/
 *   MAIL_INBOUND_SECRET  secreto compartido con Django (secreto cifrado)
 *   COPY_MAX_BYTES       opcional, por defecto 10485760 (10 MiB)
 */

const DEFAULT_MAX_BYTES = 10 * 1024 * 1024;

async function hmacHex(secret, buffer) {
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  const signature = await crypto.subtle.sign("HMAC", key, buffer);
  return Array.from(new Uint8Array(signature))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}

async function copyToDjango(message, env) {
  if (!env.MAIL_INBOUND_URL || !env.MAIL_INBOUND_SECRET) return;
  const maxBytes = Number(env.COPY_MAX_BYTES || DEFAULT_MAX_BYTES);
  if (!Number.isFinite(maxBytes) || message.rawSize > maxBytes) return;
  const buffer = await new Response(message.raw).arrayBuffer();
  const signature = await hmacHex(env.MAIL_INBOUND_SECRET, buffer);
  const response = await fetch(env.MAIL_INBOUND_URL, {
    method: "POST",
    headers: {
      "Content-Type": "message/rfc822",
      "X-Mail-Signature": signature,
      "X-Mail-Envelope-From": message.from || "",
      "X-Mail-Envelope-To": message.to || "",
    },
    body: buffer,
  });
  if (!response.ok) {
    throw new Error(`Django respondió HTTP ${response.status}`);
  }
}

export default {
  async email(message, env) {
    const destinations = [env.RESEND_FORWARD_TO, env.PERSONAL_FORWARD_TO].filter(Boolean);
    if (!destinations.length) {
      message.setReject("Falta configurar RESEND_FORWARD_TO o PERSONAL_FORWARD_TO");
      return;
    }

    const results = await Promise.allSettled(
      destinations.map((destination) => message.forward(destination))
    );
    const failures = results.filter((result) => result.status === "rejected");
    if (failures.length === destinations.length) {
      // Ningún reenvío funcionó: dejar que el remitente reintente.
      throw failures[0].reason || new Error("No se pudo reenviar el correo");
    }
    failures.forEach((failure) => console.error("Reenvío fallido:", failure.reason));

    // La copia para análisis es best-effort: un fallo aquí no rebota el correo.
    try {
      await copyToDjango(message, env);
    } catch (error) {
      console.error("Copia a Django fallida:", error);
    }
  },
};
