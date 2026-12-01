# Deploy de VentaTalk (demo)

Desde 2026-12-01 todo corre en **Vercel** (plan Hobby) con **Neon** como base de datos. El VPS con Docker + nginx ya no se usa; `docker-compose.prod.yml` queda solo como referencia.

| Proyecto Vercel | Repo · Root Directory | Dominio |
|---|---|---|
| `ventatalk-api` | `ventatalk` · `backend` (preset FastAPI, entrypoint `app/main.py`) | api.ventatalk.com |
| `ventatalk-app` | `ventatalk` · `frontend` | app.ventatalk.com |
| `ventatalk-web` | `ventatalk-web` · raíz | ventatalk.com (www redirige) |

Push a `main` despliega solo. No hay workflows de deploy en GitHub Actions.

## Variables de entorno

**ventatalk-api**

| Variable | Valor |
|---|---|
| `DATABASE_URL` | Conexión **directa** de Neon (`DATABASE_URL_UNPOOLED`). `app/core/db_url.py` la adapta a asyncpg (quita `sslmode`/`channel_binding`, activa SSL). |
| `SECRET_KEY` | `openssl rand -hex 32` |
| `APP_ENV` | `demo` (no `production`: así `/docs` queda visible) |
| `APP_URL` | `https://app.ventatalk.com` |
| `WIDGET_ORIGIN` | `https://ventatalk.com` |
| `DEMO_MODE` | `true` |
| `DEMO_BUSINESS_ID` | `5a168eb0-922a-5e46-adb0-294119e510c4` (fijo, lo genera `seed_demo.py`) |
| `WIDGET_BUSINESS_ID` | ID del negocio "VentaTalk Web" que imprime `seed_demo.py` |
| `OPENAI_API_KEY` | Vacío en la demo. Definirlo activa la IA. |
| `REDIS_URL` | Vacío = rate limiting desactivado. Opcional: Upstash (`rediss://...`). |
| `CORS_EXTRA_ORIGINS` | Opcional, orígenes extra separados por coma. |

**ventatalk-app**: `NEXT_PUBLIC_API_URL=https://ventatalk-api.vercel.app` (o `https://api.ventatalk.com`), `NEXT_PUBLIC_DEMO_EMAIL=demo@ventatalk.com`, `NEXT_PUBLIC_DEMO_PASSWORD` (pública: se muestra en el botón de demo).

**ventatalk-web**: `NEXT_PUBLIC_API_URL`; `NEXT_PUBLIC_CHAT_WIDGET_ENABLED=true` solo cuando haya créditos de OpenAI.

Cambiar una variable requiere **Redeploy**.

## Migraciones y datos demo

Vercel no corre migraciones. Desde `backend/`:

```bash
python3 -m venv /tmp/vtenv && /tmp/vtenv/bin/pip install -q -r requirements.txt
read -rs VT_DB   # pegar DATABASE_URL_UNPOOLED de Neon
DATABASE_URL="$VT_DB" SECRET_KEY=x PYTHONPATH=. /tmp/vtenv/bin/alembic upgrade head
DATABASE_URL="$VT_DB" SECRET_KEY=x DEMO_PASSWORD="..." /tmp/vtenv/bin/python seed_demo.py
```

El seed borra y recrea la cuenta demo. El 60% de las conversaciones cae dentro del mes en curso (los KPIs del dashboard son mensuales), así que conviene **volver a sembrar a inicios de cada mes** o antes de una entrevista.

## DNS (Cloudflare personal)

| Tipo | Nombre | Destino | Proxy |
|---|---|---|---|
| CNAME | `@`, `www` | valor de Vercel del proyecto `ventatalk-web` | **DNS only** |
| CNAME | `app` | valor de Vercel de `ventatalk-app` | **DNS only** |
| CNAME | `api` | valor de Vercel de `ventatalk-api` | **DNS only** |
| MX / TXT | Google Workspace (MX, DKIM, SPF, verificación) | — | **No tocar** |

Con la nube naranja, Vercel no puede emitir SSL.

## Limitaciones conocidas de la versión serverless

- **Celery no corre:** follow-ups automáticos y reseteo mensual desactivados. Alternativas: Vercel Cron llamando un endpoint (Hobby: 1 vez al día) o Vercel Queues.
- **Webhook de WhatsApp:** procesa con `BackgroundTasks`, que en serverless puede cortarse al responder. Antes de reactivar el bot, procesar de forma síncrona o usar Vercel Queues.
- **Plan Hobby:** solo uso no comercial. Stripe debe quedar en modo test o desactivado mientras sea una demo.
- **Neon Free:** la base se suspende sin uso; la primera request posterior tarda un poco más.

## Pendientes

- Parpadeo en `app.ventatalk.com`: `/` redirige a `/dashboard` y recién ahí se valida la sesión. Validar en `middleware.ts` antes de renderizar.
- Mostrar el mensaje del 403 de la cuenta demo en el frontend (hoy puede verse como error genérico).
- Actualizar `ventatalk-web` a Next 15 y revisar las alertas de Dependabot.
