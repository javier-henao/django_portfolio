# Worker de correo para `contacto@javierhenao.com`

Reenvía cada correo entrante a dos destinos verificados en Cloudflare Email
Routing (tu correo personal y la dirección de recepción de Resend Inbox) y
manda una copia firmada al panel Django para respaldo y análisis de adjuntos.

## Configuración (una sola vez)

1. **Resend → Inboxes → Create inbox**
   - Dirección: `contacto` en el dominio `javierhenao.com`.
   - Elige *forward existing address* (tu MX sigue en Cloudflare). Copia el
     **Inbox ID** y la **receiving address** que muestra Resend.
2. **Resend → API keys → Create API key**
   - Permiso **Full access** (solo se guarda en el servidor de Railway).
3. **Cloudflare → Email Routing → Destination addresses**
   - Verifica tu correo personal (probablemente ya lo tienes) y la dirección
     de recepción de Resend (el correo de verificación llega al Inbox de
     Resend; puedes abrirlo desde su dashboard).
4. **Cloudflare → Email Routing → Email Workers**
   - Crea el Worker con este `worker.js` y asígnale la ruta personalizada
     `contacto@javierhenao.com` (sustituye la regla anterior de reenvío).
   - Variables: `MAIL_INBOUND_URL=https://javierhenao.com/panel/correo/webhooks/inbound/`
     `COPY_MAX_BYTES=10485760`.
   - Secretos: `MAIL_INBOUND_SECRET` (el mismo que en Railway),
     `RESEND_FORWARD_TO` (receiving address de Resend) y
     `PERSONAL_FORWARD_TO` (tu correo personal).
5. **Railway → Variables del servicio `web`**
   - `RESEND_INBOX_API_KEY`: la clave Full access.
   - `RESEND_INBOX_ID`: el ID del Inbox.
   - `MAIL_INBOUND_SECRET`: secreto largo y aleatorio para la copia a Django.
   - `RESEND_WEBHOOK_SECRET`: lo obtienes al crear el webhook en Resend
     (paso 6).
   - Opcionales: `RESEND_DAILY_LIMIT=100`, `RESEND_MONTHLY_LIMIT=3000`,
     `RESEND_INBOX_ADDRESS=contacto@javierhenao.com`.
6. **Resend → Webhooks → Add Webhook**
   - URL: `https://javierhenao.com/panel/correo/webhooks/resend/`
   - Eventos: `inbox.email.received` (obligatorio) y, para la línea de tiempo de
     entrega/lectura: `inbox.email.sent`, `email.sent`, `email.delivered`,
     `email.delivery_delayed`, `email.bounced`, `email.failed`,
     `email.suppressed`, `email.opened` y `email.clicked`.
   - Copia el signing secret (`whsec_…`) a `RESEND_WEBHOOK_SECRET` en Railway.
   - `email.opened` solo llega si activas **Open Tracking** en Resend para
     `javierhenao.com` (añade el CNAME de tracking que indique Resend).
7. **DNS (Cloudflare)** — añade DMARC si no existe:
   - Tipo `TXT`, nombre `_dmarc`, valor
     `v=DMARC1; p=none; rua=mailto:contacto@javierhenao.com`.
8. **Prueba**: envía un correo a `contacto@javierhenao.com` y verifica que
   llega a tu correo personal, aparece en `/panel/correo/` y su adjunto se
   puede analizar en `/panel/archivos/`.

## Despliegue del Worker con Wrangler

```bash
cd cloudflare/email-worker
wrangler login
wrangler deploy
wrangler secret put MAIL_INBOUND_SECRET
wrangler secret put RESEND_FORWARD_TO
wrangler secret put PERSONAL_FORWARD_TO
```

La copia a Django llega como `message/rfc822` firmada con
`X-Mail-Signature` (HMAC-SHA256 en hexadecimal sobre el cuerpo crudo); el
webhook de Django la rechaza si la firma no coincide o si el correo supera
`PRIVATE_MAIL_MAX_BYTES` (10 MiB por defecto).
