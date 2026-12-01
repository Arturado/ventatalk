# VentaTalk — Vendedor IA para WhatsApp + CRM

SaaS B2B multi-tenant para PYMEs latinoamericanas: una IA entrenada con el catálogo del negocio responde por WhatsApp, gestiona leads y envía follow-ups automáticos. Incluye CRM, analítica e integraciones de e-commerce (WooCommerce, Jumpseller, Shopify, Bsale, MercadoLibre).

> **Estado:** proyecto discontinuado como negocio (2026) y publicado como **demo pública** con datos ficticios.
> Demo: https://app.ventatalk.com → botón **"Entrar como demo"** (cuenta de solo lectura) · API: https://api.ventatalk.com/docs

## Arquitectura

| Pieza | Repo / carpeta | Stack | Producción |
|---|---|---|---|
| API | `ventatalk/backend` | Python 3.12, FastAPI, SQLAlchemy async, Alembic | Vercel (`ventatalk-api`) → api.ventatalk.com |
| Dashboard | `ventatalk/frontend` | Next.js 15, React, Tailwind, Zustand | Vercel (`ventatalk-app`) → app.ventatalk.com |
| Landing | repo `ventatalk-web` | Next.js 14, Tailwind | Vercel (`ventatalk-web`) → ventatalk.com |
| Superadmin | repo `ventatalk-admin` | Next.js 16 | No publicado |
| Base de datos | — | PostgreSQL + pgvector | Neon (`neon-ventatalk-db`) |
| Workers | `backend/app/workers` | Celery + Redis | **Desactivados en la demo** (ver abajo) |

Flujo del bot: webhook de Meta → clasificación de intención → RAG sobre el catálogo (pgvector) → respuesta con OpenAI → registro de lead y, si corresponde, secuencia de follow-up.

## Modo demo

- `DEMO_MODE=true` + `DEMO_BUSINESS_ID`: la cuenta demo es de **solo lectura** (cualquier escritura responde 403) y el registro de cuentas queda deshabilitado (`app/core/demo.py`).
- Datos ficticios de "Bici Sur" (tienda de bicicletas inventada): `backend/seed_demo.py`. Es idempotente y usa un ID fijo, así que se puede volver a sembrar sin cambiar variables.
- **Sin IA activa:** no hay `OPENAI_API_KEY`. El chat widget de la landing se oculta hasta definir `NEXT_PUBLIC_CHAT_WIDGET_ENABLED=true`.
- **Sin workers:** Celery (follow-ups cada 60 s y reseteo mensual) no corre en serverless. Los follow-ups de la demo están sembrados.

Despliegue, variables y DNS: ver [DEPLOY.md](./DEPLOY.md).

## Desarrollo local

```bash
docker compose up -d                      # db (pgvector), redis, api, worker, beat, frontend
docker compose exec api alembic upgrade head
docker compose exec api python seed_demo.py
```

| Servicio | URL |
|---|---|
| Dashboard | http://localhost:3000 |
| API / Swagger | http://localhost:8000/docs |

Tests: `cd backend && pip install -r requirements-dev.txt && pytest` (config en `pytest.ini`).

## Estructura

```
ventatalk/
├── backend/
│   ├── app/
│   │   ├── api/v1/endpoints/   # REST: auth, business, conversations, contacts, leads, analytics, integrations, billing, webhook, widget
│   │   ├── core/               # config, DB (db_url.py normaliza URLs de Neon), auth, rate limit, modo demo
│   │   ├── models/             # SQLAlchemy + pgvector
│   │   ├── services/           # IA, WhatsApp, integraciones e-commerce
│   │   └── workers/            # Celery (follow-ups, billing)
│   ├── migrations/             # Alembic (001 → 009)
│   └── seed_demo.py
├── frontend/                   # Dashboard Next.js
└── docker-compose.yml          # solo desarrollo local
```

## Lecciones del proyecto

- Los tres pilotos concentraban sus ventas en Instagram, no en WhatsApp: el canal elegido no coincidía con dónde vendían los clientes.
- Faltó feedback honesto temprano y hubo demasiadas features antes de validar el MVP.
- Técnicamente: multi-tenant desde el día uno, RAG con pgvector, integraciones con 5 plataformas de e-commerce y despliegue migrado de VPS con Docker a serverless.
