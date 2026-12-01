# VentaTalk — GEMINI.md (Estado del Proyecto & Contexto)

> Documento de contexto activo para iteraciones con AI colaboradores.
> Última actualización: Diciembre 2026 — Demo pública en Vercel + Neon

---

## 1. Resumen Ejecutivo
VentaTalk es un SaaS B2B multi-tenant de ventas asistidas por IA para WhatsApp + CRM orientado a PYMEs en Latinoamérica. 
Discontinuado como negocio en 2026. Hoy el objetivo es una **demo pública estable** (https://app.ventatalk.com) para mostrar el producto y la arquitectura en entrevistas.

---

## 2. Estado de la Infraestructura (actualizado 2026-12-01)

> El proyecto se discontinuó como negocio y quedó publicado como **demo pública** para entrevistas. Detalle completo en `DEPLOY.md`.

### Producción (Vercel + Neon)
- **API:** Vercel `ventatalk-api` (Root `backend`, FastAPI) → https://api.ventatalk.com (Swagger en `/docs`, `APP_ENV=demo`).
- **Dashboard:** Vercel `ventatalk-app` (Root `frontend`) → https://app.ventatalk.com, con botón "Entrar como demo".
- **Landing:** Vercel `ventatalk-web` (repo `ventatalk-web`) → https://ventatalk.com.
- **DB:** Neon `neon-ventatalk-db` (Postgres + pgvector). Migraciones Alembic hasta `009_plan_type_max`.
- **Datos:** ficticios ("Bici Sur"), generados con `backend/seed_demo.py`. Los datos de los pilotos reales **no** se migraron.
- **Modo demo:** `DEMO_MODE=true` → cuenta demo de solo lectura (403 en escrituras) y registro deshabilitado.
- **Desactivado:** IA (sin `OPENAI_API_KEY`), Celery/Redis (no hay workers en serverless), chat widget de la landing, Stripe live.
- **DNS:** Cloudflare personal, CNAME a Vercel con proxy desactivado. MX/TXT de Google Workspace intactos.
- **Retirado:** VPS Donweb con Docker + nginx y los workflows de deploy por SSH.

### Entorno Local
- Docker Compose (`docker-compose.yml`) con pgvector, Redis, API, worker, beat y frontend.
- Datos de prueba: `python seed_demo.py` (cuenta `demo@ventatalk.com`).

## 3. Stack Técnico

- **Backend:** Python 3.12, FastAPI, SQLAlchemy (async), PostgreSQL + pgvector, Redis, Celery.
- **Frontend:** Next.js 15+, React, TypeScript, Tailwind CSS.
- **WordPress Plugin (v1.2.0):** PHP, CSS (VentaTalk palette), JS (vanilla). Sincronización en tiempo real vía WooCommerce Hooks.
- **Infra:** Docker Compose, Nginx.

---

## 4. Comandos Clave de Trabajo Local

Siempre ejecutar desde la carpeta `backend/` con el entorno virtual activado (`source ../venv/bin/activate`):

```bash
# 1. Correr migraciones de Alembic
DATABASE_URL="postgresql+asyncpg://ventatalk:posgres@localhost:5432/ventatalk_db" DATABASE_URL_SYNC="postgresql://ventatalk:posgres@localhost:5432/ventatalk_db" PYTHONPATH=. alembic upgrade head

# 2. Levantar el servidor FastAPI Backend
DATABASE_URL="postgresql+asyncpg://ventatalk:posgres@localhost:5432/ventatalk_db" DATABASE_URL_SYNC="postgresql://ventatalk:posgres@localhost:5432/ventatalk_db" PYTHONPATH=. uvicorn app.main:app --reload --port 8000
```

---

## 5. Plugin WordPress VentaTalk (v1.2.0)

El plugin ha sido actualizado a la versión **1.2.0** con las siguientes mejoras:
- **Menú Top-Level:** Ubicado en la barra lateral principal de WP-Admin (Posición 58, debajo de WooCommerce).
- **UI/UX Refinada:** Interfaz tipo Dashboard con paleta VentaTalk (Verde `#10B981`, fondos claros, cards con sombras).
- **Handshake de Dominio:** Validación automática del token contra `/api/v1/integrations/woocommerce/verify` para "atar" el token al sitio.
- **Tracking 2.0:** Sincronización de productos incluye ahora el campo `product_url`.

---

## 6. Roadmap (demo)

1. Reactivar IA cuando haya créditos de OpenAI: `OPENAI_API_KEY` en `ventatalk-api` y `NEXT_PUBLIC_CHAT_WIDGET_ENABLED=true` en `ventatalk-web`.
2. Webhook WhatsApp serverless-safe (sin `BackgroundTasks`) antes de reactivar el bot.
3. Follow-ups vía Vercel Cron o Queues en reemplazo de Celery beat.
4. UX: validar la sesión en `middleware.ts` (parpadeo en `/`) y mostrar el mensaje del 403 demo.
5. `ventatalk-web` a Next 15 y triage de Dependabot.

## 7. Lecciones Técnicas & Guardrails

1. **Variables de Entorno Pydantic:** Pydantic Settings prioriza variables de shell sobre `.env`.
2. **Carga de Modelos:** Centralizado en `app.models.models`.
3. **Persistencia en Docker:** No borrar volúmenes ante fallos de auth; usar `ALTER USER` vía `docker exec`.
4. **Regla de Oro Git:** Cambios locales → GitHub (`main`) → Vercel despliega solo. Migraciones se corren a mano contra Neon (ver `DEPLOY.md`).
5. **WordPress Admin CSS:** Encolar estilos custom únicamente en las páginas del plugin para evitar conflictos.
6. **Neon + asyncpg:** asyncpg no acepta `sslmode`/`channel_binding` en la URL; `app/core/db_url.py` los quita y activa SSL. En Vercel se usa `NullPool`.
7. **Enum `plan_type`:** la migración inicial lo creó como `starter|pro|business`, pero el modelo usa `max`. Corregido en `009_plan_type_max`.
8. **Middlewares:** CORS debe ser el middleware más externo (último `add_middleware`) para que los 403/429 lleven headers CORS.
