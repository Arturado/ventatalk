#!/usr/bin/env python3
"""
seed_demo.py — Datos ficticios para la demo pública de VentaTalk.

Crea "Bici Sur" (tienda de bicicletas inventada) con catálogo, 30 días de
conversaciones, leads en todas las etapas, pedidos, cupones y una secuencia
de follow-up. Ningún dato proviene de clientes reales.

Es idempotente: si la cuenta demo ya existe, la borra (cascade) y la recrea.

Uso (desde backend/):
  DATABASE_URL="postgresql://...neon.tech/neondb?sslmode=require" \\
  SECRET_KEY=x DEMO_PASSWORD="tu-clave" python seed_demo.py

Al final imprime el DEMO_BUSINESS_ID y el WIDGET_BUSINESS_ID para Vercel.
"""
import asyncio
import os
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.db_url import async_db_url
from app.core.plan_limits import get_plan_features, get_plan_limits
from app.core.security import hash_password
from app.models.models import (
    Business, CatalogItem, Contact, Conversation, ConversationStatus, Coupon,
    FollowUpLog, FollowUpSequence, FollowUpStatus, FollowUpStep, Lead, LeadStage,
    Message, MessageIntent, MessageRole, MessageType, Order, PlanType,
)

DEMO_EMAIL = "demo@ventatalk.com"
DEMO_PASSWORD = os.getenv("DEMO_PASSWORD", "demo-ventatalk")
WIDGET_EMAIL = "widget@ventatalk.com"
# ID fijo: DEMO_BUSINESS_ID en Vercel no cambia aunque se vuelva a sembrar
DEMO_BUSINESS_ID = uuid.uuid5(uuid.NAMESPACE_DNS, "demo.ventatalk.com")

rng = random.Random(42)  # determinista: la demo siempre se ve igual

CATALOG = [
    ("Bicicleta Urbana Andes 28\"", "Cuadro de aluminio, 7 velocidades Shimano, guardabarros y parrilla.", 349_990, "Bicicletas"),
    ("Bicicleta MTB Cordillera 29\"", "Suspensión delantera 100 mm, frenos de disco hidráulicos, 1x12.", 899_990, "Bicicletas"),
    ("Bicicleta Ruta Pacífico", "Cuadro carbono, grupo 105 2x11, 8,4 kg.", 1_690_000, "Bicicletas"),
    ("Bicicleta Infantil Pudú 16\"", "Para 4 a 6 años, rueditas removibles.", 129_990, "Bicicletas"),
    ("E-Bike Valparaíso", "Motor central 250 W, batería 500 Wh, autonomía 80 km.", 2_190_000, "Eléctricas"),
    ("Casco Urbano Reflex", "Certificación CE, luz LED trasera integrada.", 39_990, "Accesorios"),
    ("Candado U-Lock Pro", "Acero endurecido 16 mm, nivel de seguridad 9/10.", 44_990, "Accesorios"),
    ("Luces USB Delantera + Trasera", "400 lúmenes, recargables, 5 modos.", 24_990, "Accesorios"),
    ("Bombín de Pie con Manómetro", "Válvula Presta y Schrader, hasta 160 psi.", 29_990, "Accesorios"),
    ("Cámara 29x2.1", "Válvula Presta 48 mm.", 7_990, "Repuestos"),
    ("Cadena 12V", "Compatible Shimano/SRAM 12 velocidades.", 34_990, "Repuestos"),
    ("Pastillas de Freno Orgánicas", "Par, compatibles Shimano Deore.", 12_990, "Repuestos"),
    ("Mantención Básica", "Ajuste de cambios y frenos, lubricación, revisión general. 48 h.", 25_000, "Servicios"),
    ("Mantención Full", "Desarme completo, limpieza ultrasónica, cambio de cables.", 59_000, "Servicios"),
    ("Bike Fit Profesional", "Ajuste biomecánico de 90 minutos con informe.", 70_000, "Servicios"),
]

NOMBRES = [
    "Ignacio Fuentes", "Daniela Reyes", "Matías Contreras", "Fernanda Vidal", "Tomás Herrera",
    "Josefa Navarro", "Benjamín Castro", "Antonia Paredes", "Joaquín Morales", "Catalina Rivas",
    "Sebastián Araya", "Isidora Pizarro", "Vicente Espinoza", "Martina Cáceres", "Diego Sepúlveda",
    "Florencia Bravo", "Lucas Figueroa", "Emilia Valenzuela", "Agustín Molina", "Trinidad Gallardo",
    "Felipe Orellana", "Javiera Salinas", "Maximiliano Tapia", "Constanza Vera", "Nicolás Riquelme",
    "Amanda Carrasco", "Cristóbal Méndez", "Sofía Aguilera", "Gabriel Olivares", "Renata Zúñiga",
    "Pablo Jara", "Valentina Lagos", "Martín Bustos", "Rocío Saavedra", "Andrés Alarcón",
    "Paula Cortés", "Francisco Leiva", "Camila Ortiz", "Rodrigo Peña", "Elisa Toledo",
]

# (intención, etapa del lead, estado de la conversación, guion)
# Guion: lista de (rol, texto). {p} = producto, {precio} = precio formateado
SCRIPTS = [
    (MessageIntent.QUOTE_REQUEST, LeadStage.QUOTED, ConversationStatus.AI_HANDLING, [
        (MessageRole.USER, "Hola! cuánto sale la {p}?"),
        (MessageRole.ASSISTANT, "¡Hola! 🚲 La {p} tiene un valor de {precio}. ¿Te gustaría que te reserve una para probarla en tienda?"),
        (MessageRole.USER, "tienen en talla M?"),
        (MessageRole.ASSISTANT, "Sí, tenemos talla M disponible. Te dejo el link para revisarla y, si quieres, la apartamos por 48 horas sin costo."),
    ]),
    (MessageIntent.PURCHASE, LeadStage.CLOSED_WON, ConversationStatus.CLOSED, [
        (MessageRole.USER, "Quiero comprar la {p}, hacen despacho?"),
        (MessageRole.ASSISTANT, "¡Excelente elección! Despachamos a todo Chile; en la RM llega en 24-48 h. ¿Te envío el link de pago?"),
        (MessageRole.USER, "dale"),
        (MessageRole.ASSISTANT, "Listo, aquí está tu link de pago seguro. Apenas se confirme te llega el número de seguimiento 🙌"),
        (MessageRole.USER, "pagado!"),
        (MessageRole.ASSISTANT, "¡Pago recibido! Gracias por tu compra. Tu pedido sale mañana."),
    ]),
    (MessageIntent.OBJECTION, LeadStage.CLOSED_LOST, ConversationStatus.CLOSED, [
        (MessageRole.USER, "la {p} está muy cara, en otro lado la vi más barata"),
        (MessageRole.ASSISTANT, "Entiendo. Nuestro precio incluye armado profesional, primera mantención gratis y garantía de 2 años. ¿Te sirve pagarla en 6 cuotas sin interés?"),
        (MessageRole.USER, "no gracias, voy a esperar"),
    ]),
    (MessageIntent.SCHEDULING, LeadStage.INTERESTED, ConversationStatus.AI_HANDLING, [
        (MessageRole.USER, "Necesito agendar una mantención, tienen hora esta semana?"),
        (MessageRole.ASSISTANT, "¡Claro! La Mantención Básica cuesta $25.000 y queda lista en 48 h. Tenemos cupos el jueves y viernes en la mañana. ¿Cuál te acomoda?"),
        (MessageRole.USER, "jueves temprano"),
        (MessageRole.ASSISTANT, "Agendado para el jueves a las 9:30. Te enviaremos un recordatorio el día anterior 👍"),
    ]),
    (MessageIntent.COMPLAINT, LeadStage.INTERESTED, ConversationStatus.HUMAN_ASSIGNED, [
        (MessageRole.USER, "Compré unas luces y una no carga"),
        (MessageRole.ASSISTANT, "Lamento mucho el problema. Te derivo con una persona del equipo para gestionar el cambio por garantía de inmediato."),
        (MessageRole.AGENT, "Hola, soy Carla de Bici Sur. Tráela cuando puedas y te la cambiamos en el momento, sin costo."),
    ]),
    (MessageIntent.GENERAL_INFO, LeadStage.NEW, ConversationStatus.AI_HANDLING, [
        (MessageRole.USER, "Hola, cuál es el horario de la tienda?"),
        (MessageRole.ASSISTANT, "¡Hola! Atendemos de lunes a viernes de 10:00 a 19:00 y sábados de 10:00 a 14:00. ¿Buscas algo en particular?"),
    ]),
]

# Probabilidades de cada guion (más cotizaciones y compras: es una demo de ventas)
WEIGHTS = [30, 22, 12, 14, 6, 16]


def clp(n: float) -> str:
    return "$" + f"{int(n):,}".replace(",", ".")


async def main() -> None:
    settings = get_settings()
    url, connect_args = async_db_url(settings.DATABASE_URL)
    engine = create_async_engine(url, poolclass=NullPool, connect_args=connect_args)
    Session = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    now = datetime.now(timezone.utc)

    async with Session() as db:
        # ── Reset idempotente ────────────────────────────────────────
        await db.execute(text("DELETE FROM businesses WHERE email = :e"), {"e": DEMO_EMAIL})
        await db.commit()

        limits = get_plan_limits("pro")
        business = Business(
            id=DEMO_BUSINESS_ID,
            name="Bici Sur",
            slug="bici-sur-demo",
            email=DEMO_EMAIL,
            hashed_password=hash_password(DEMO_PASSWORD),
            ai_tone="amigable",
            ai_instructions=(
                "Tienda de bicicletas en Santiago. Ofrecer siempre 6 cuotas sin interés "
                "en compras sobre $300.000 y primera mantención gratis con cada bicicleta."
            ),
            ai_enabled=True,
            plan=PlanType.PRO,
            features=get_plan_features("pro"),
            max_phone_numbers=limits["max_phone_numbers"],
            max_conversations_per_month=limits["max_conversations_per_month"],
            max_catalog_items=limits["max_catalog_items"],
            billing_cycle="monthly",
            is_active=True,
            integrations={},
        )
        db.add(business)
        await db.flush()

        # ── Catálogo ─────────────────────────────────────────────────
        items = []
        for i, (name, desc, price, cat) in enumerate(CATALOG):
            item = CatalogItem(
                business_id=business.id, name=name, description=desc, price=price,
                category=cat, is_available=True, source="woocommerce", external_id=f"demo-{i+1}",
                product_url=f"https://ventatalk.com/demo/producto/{i+1}",
            )
            db.add(item)
            items.append(item)
        await db.flush()
        products = [it for it in items if it.category in ("Bicicletas", "Eléctricas", "Accesorios")]

        # ── Secuencia de follow-up ───────────────────────────────────
        seq = FollowUpSequence(
            business_id=business.id, name="Seguimiento post-cotización",
            trigger_intent=MessageIntent.QUOTE_REQUEST, is_active=True,
        )
        db.add(seq)
        await db.flush()
        for n, delay, txt in [
            (1, 24, "Hola {{1}} 👋 ¿Pudiste revisar la cotización de Bici Sur? Te la guardamos 48 h más."),
            (2, 72, "{{1}}, esta semana tenemos 6 cuotas sin interés. ¿Te ayudo a cerrar tu compra?"),
            (3, 168, "Última oportunidad {{1}}: 10% de descuento con el código VUELVE10 hasta el domingo."),
        ]:
            db.add(FollowUpStep(sequence_id=seq.id, step_number=n, delay_hours=delay,
                                template_name=f"followup_{delay}h", message_text=txt))

        # ── Contactos, conversaciones, mensajes, leads ───────────────
        orders_created = 0
        for idx, nombre in enumerate(NOMBRES):
            script_i = rng.choices(range(len(SCRIPTS)), weights=WEIGHTS)[0]
            intent, stage, status, guion = SCRIPTS[script_i]
            product = rng.choice(products)
            # 60% dentro del mes en curso (los KPIs del dashboard son mensuales), resto en 30 días
            days_back = rng.randint(0, now.day - 1) if rng.random() < 0.6 else rng.randint(0, 29)
            started = now - timedelta(days=days_back, hours=rng.randint(0, 12), minutes=rng.randint(0, 59))
            phone = f"5698{rng.randint(1000000, 9999999)}"

            contact = Contact(
                business_id=business.id, wa_phone=phone, name=nombre,
                email=f"{nombre.split()[0].lower()}.demo{idx}@example.com",
                tags=[product.category.lower()], last_seen_at=started + timedelta(minutes=10),
                created_at=started, updated_at=started,
            )
            db.add(contact)
            await db.flush()

            conv = Conversation(
                business_id=business.id, contact_id=contact.id, phone_number_id=None,
                status=status, detected_intent=intent, channel="whatsapp",
                last_message_at=started + timedelta(minutes=2 * len(guion)),
                wa_window_expires_at=started + timedelta(hours=24),
                created_at=started, updated_at=started,
            )
            db.add(conv)
            await db.flush()

            for j, (role, content) in enumerate(guion):
                ts = started + timedelta(minutes=2 * j)
                is_ai = role == MessageRole.ASSISTANT
                db.add(Message(
                    conversation_id=conv.id, role=role, message_type=MessageType.TEXT,
                    content=content.format(p=product.name, precio=clp(product.price)),
                    wa_message_id=f"wamid.demo.{idx}.{j}", wa_status="read",
                    intent=intent if role == MessageRole.USER else None,
                    ai_tokens_used=rng.randint(350, 900) if is_ai else 0,
                    ai_cost_usd=round(rng.uniform(0.0001, 0.0004), 6) if is_ai else 0.0,
                    escalate_to_human=(role == MessageRole.ASSISTANT and status == ConversationStatus.HUMAN_ASSIGNED),
                    created_at=ts, updated_at=ts,
                ))

            db.add(Lead(
                contact_id=contact.id, business_id=business.id, stage=stage,
                estimated_value=product.price if stage in (LeadStage.QUOTED, LeadStage.CLOSED_WON, LeadStage.INTERESTED) else None,
                lost_reason="Precio (buscó alternativa más barata)" if stage == LeadStage.CLOSED_LOST else None,
                closed_at=started + timedelta(hours=1) if stage in (LeadStage.CLOSED_WON, LeadStage.CLOSED_LOST) else None,
                created_at=started, updated_at=started,
            ))

            if intent == MessageIntent.QUOTE_REQUEST:
                for n in (1, 2):
                    sched = started + timedelta(hours=24 if n == 1 else 72)
                    sent = sched <= now
                    db.add(FollowUpLog(
                        sequence_id=seq.id, contact_id=contact.id, step_number=n,
                        status=FollowUpStatus.SENT if sent else FollowUpStatus.PENDING,
                        scheduled_at=sched, sent_at=sched if sent else None,
                        wa_message_id=f"wamid.demo.fu.{idx}.{n}" if sent else None,
                    ))

            if stage == LeadStage.CLOSED_WON:
                orders_created += 1
                extra = rng.choice([it for it in items if it.category == "Accesorios"])
                total = product.price + (extra.price if extra.id != product.id else 0)
                db.add(Order(
                    business_id=business.id, source="woocommerce", external_id=f"demo-order-{idx}",
                    order_number=f"BS-{1000 + orders_created}", status="completed", total=total,
                    currency="CLP", payment_method=rng.choice(["Webpay", "Transferencia", "Mercado Pago"]),
                    customer_name=nombre, customer_email=contact.email, customer_phone=f"+{phone}",
                    items=[{"name": product.name, "qty": 1, "price": product.price, "sku": product.external_id},
                           {"name": extra.name, "qty": 1, "price": extra.price, "sku": extra.external_id}],
                    ordered_at=started + timedelta(minutes=15), synced_at=started + timedelta(minutes=20),
                    created_at=started, updated_at=started,
                ))

        for code, dtype, value, desc in [
            ("BIENVENIDA5", "percent", 5, "5% en la primera compra"),
            ("VUELVE10", "percent", 10, "Recuperación de cotizaciones (follow-up)"),
            ("DESPACHOGRATIS", "fixed", 5990, "Despacho gratis en la RM"),
        ]:
            db.add(Coupon(business_id=business.id, source="woocommerce", code=code,
                          discount_type=dtype, discount_value=value, is_active=True,
                          usage_count=rng.randint(3, 25), description=desc,
                          expires_at=now + timedelta(days=60)))

        business.conversations_this_month = len(NOMBRES)
        business.conversations_reset_at = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        # ── Negocio interno del chat widget de la landing ────────────
        res = await db.execute(select(Business).where(Business.email == WIDGET_EMAIL))
        widget = res.scalar_one_or_none()
        if not widget:
            widget = Business(
                name="VentaTalk Web", slug="ventatalk-web", email=WIDGET_EMAIL,
                hashed_password=hash_password(os.urandom(32).hex()), ai_tone="amigable",
                ai_enabled=True, plan=PlanType.MAX, max_phone_numbers=0,
                max_conversations_per_month=100_000, features={}, integrations={},
            )
            db.add(widget)

        await db.commit()

        print("✅ Demo creada: Bici Sur")
        print(f"   {len(CATALOG)} productos · {len(NOMBRES)} conversaciones · {orders_created} pedidos")
        print()
        print(f"   Login demo:  {DEMO_EMAIL} / {DEMO_PASSWORD}")
        print()
        print("   Variables para Vercel (proyecto API):")
        print(f"   DEMO_BUSINESS_ID={business.id}")
        print(f"   WIDGET_BUSINESS_ID={widget.id}")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
