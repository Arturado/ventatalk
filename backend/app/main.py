from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.rate_limit import RateLimitMiddleware
from app.core.demo import DemoReadOnlyMiddleware
from app.api.v1.endpoints import auth, webhook, business, conversations, analytics, phone_numbers, integrations, tracking, chat_widget, billing, admin
from app.api.v1.endpoints.contacts import contacts_router, leads_router

settings = get_settings()
logging.basicConfig(
    level=logging.INFO if settings.APP_ENV == "development" else logging.WARNING,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.getLogger(__name__).info(f"VentaTalk API iniciando [{settings.APP_ENV}]")
    yield


app = FastAPI(
    title="VentaTalk API",
    version="1.0.0",
    docs_url="/docs" if not settings.is_production else None,
    redoc_url=None,
    lifespan=lifespan,
)

_cors_origins = list({
    "http://localhost:3000",
    "http://localhost:3001",
    "http://localhost:3002",
    settings.APP_URL,                        # https://app.ventatalk.com
    settings.WIDGET_ORIGIN,                  # https://ventatalk.com
    "https://admin.ventatalk.com",
    *[o.strip() for o in settings.CORS_EXTRA_ORIGINS.split(",") if o.strip()],
})

app.add_middleware(RateLimitMiddleware)
app.add_middleware(DemoReadOnlyMiddleware)
# CORS se agrega al final para quedar como middleware más externo: así las
# respuestas 403/429 de los middlewares internos también llevan headers CORS
# y el navegador muestra el error real en vez de un error de CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PREFIX = "/api/v1"
app.include_router(auth.router,          prefix=PREFIX)
app.include_router(business.router,      prefix=PREFIX)
app.include_router(conversations.router, prefix=PREFIX)
app.include_router(contacts_router,      prefix=PREFIX)
app.include_router(leads_router,         prefix=PREFIX)
app.include_router(analytics.router,     prefix=PREFIX)
app.include_router(phone_numbers.router, prefix=PREFIX)
app.include_router(integrations.router,  prefix=PREFIX)
app.include_router(tracking.router,      prefix=PREFIX)
app.include_router(tracking.public_router)         # /track/{token} — sin prefijo, público
app.include_router(chat_widget.router,   prefix=PREFIX)  # /api/v1/chat/widget — sin auth
app.include_router(billing.router,       prefix=PREFIX)
app.include_router(admin.router,         prefix=PREFIX)
app.include_router(webhook.router)


@app.get("/health")
async def health():
    return {"status": "ok", "env": settings.APP_ENV}