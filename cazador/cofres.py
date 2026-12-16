"""Cofres, rarezas, reliquias y llaves.

Hay tres cofres: el diario (todas las diarias), el de la semana perfecta (los
cinco dias del sistema con mision de racha) y el de portal (al superar el
portal de la semana). Al abrirlo se tira la rareza; la racha la empuja hacia
arriba y el origen fija un minimo. Nada de lo que sale da XP: paginas del
Codice, runas (5 forjan un escudo), reliquias de coleccion, marcos, llaves de
portal y, en los legendarios, escudos.
"""
from __future__ import annotations

import datetime as dt
import random

from django.apps import apps
from django.db import transaction
from django.utils import timezone

from .models import Aviso, Cazador, Cofre, Escudo, Logro

# --- Rarezas ------------------------------------------------------------------------

RAREZAS = {
    "comun": {"nombre": "Común", "plural": "comunes", "color": "var(--color-ink-2)"},
    "raro": {"nombre": "Raro", "plural": "raros", "color": "var(--color-xp)"},
    "epico": {"nombre": "Épico", "plural": "épicos", "color": "var(--color-violeta)"},
    "legendario": {"nombre": "Legendario", "plural": "legendarios", "color": "var(--color-warn)"},
}
ORDEN_RAREZAS = list(RAREZAS)

# Probabilidad de cada rareza segun la racha comercial del dia en que se abre.
PESOS_RAREZA = (
    (15, (40, 38, 17, 5)),
    (5, (50, 34, 13, 3)),
    (0, (62, 28, 8, 2)),
)

# Minimo garantizado por origen y por dificultad del portal.
MINIMO_SEMANAL = "raro"
MINIMO_PORTAL = {"E": "comun", "C": "raro", "A": "epico", "S": "legendario"}

# Que puede salir en cada rareza y con que peso.
BOTIN_POR_RAREZA = {
    "comun": (("codice", 45), ("runas", 35), ("reliquia", 20)),
    "raro": (("runas", 35), ("reliquia", 35), ("marco", 15), ("codice", 15)),
    "epico": (("runas", 25), ("reliquia", 35), ("marco", 20), ("llave", 20)),
    "legendario": (("escudo", 40), ("reliquia", 40), ("llave", 20)),
}
RUNAS_POR_RAREZA = {"comun": 1, "raro": 2, "epico": 3, "legendario": 4}


def subir_rareza(rareza: str, pasos: int = 1) -> str:
    i = min(len(ORDEN_RAREZAS) - 1, ORDEN_RAREZAS.index(rareza) + pasos)
    return ORDEN_RAREZAS[i]


def mayor_rareza(a: str, b: str) -> str:
    return a if ORDEN_RAREZAS.index(a) >= ORDEN_RAREZAS.index(b) else b


def pesos_de_rareza(racha: int) -> tuple[int, ...]:
    for desde, pesos in PESOS_RAREZA:
        if racha >= desde:
            return pesos
    return PESOS_RAREZA[-1][1]


def tirar_rareza(rng: random.Random, racha: int, minima: str = "comun") -> str:
    tirada = rng.choices(ORDEN_RAREZAS, weights=pesos_de_rareza(racha), k=1)[0]
    return mayor_rareza(tirada, minima)


# --- Reliquias ----------------------------------------------------------------------
#
# Coleccionables con su linea de historia. No hacen nada: se guardan en Estado
# y completar una rareza entera da titulo.

RELIQUIAS = [
    # Comunes
    {"clave": "tiza-del-primer-boceto", "nombre": "Tiza del primer boceto", "rareza": "comun",
     "texto": "Con ella se dibujó la primera web antes de cobrarla."},
    {"clave": "taza-de-las-ocho", "nombre": "Taza de las ocho", "rareza": "comun",
     "texto": "Sigue caliente cuando llegan los avisos de la mañana."},
    {"clave": "libreta-de-contactos", "nombre": "Libreta de contactos", "rareza": "comun",
     "texto": "Seis nombres por semana. Ni uno menos."},
    {"clave": "destornillador-del-servidor", "nombre": "Destornillador del servidor", "rareza": "comun",
     "texto": "Aprieta lo que el despliegue afloja."},
    {"clave": "posit-del-precio", "nombre": "Pósit del precio", "rareza": "comun",
     "texto": "350 €. Escrito antes de la llamada para no dudar."},
    {"clave": "auriculares-de-foco", "nombre": "Auriculares de foco", "rareza": "comun",
     "texto": "Noventa minutos sin notificaciones."},
    # Raras
    {"clave": "pluma-del-presupuesto", "nombre": "Pluma del presupuesto cerrado", "rareza": "raro",
     "texto": "Firma lo que cuesta, no lo que da miedo pedir."},
    {"clave": "brujula-del-sector", "nombre": "Brújula del sector", "rareza": "raro",
     "texto": "Apunta siempre al cliente que ya entiendes."},
    {"clave": "reloj-del-seguimiento", "nombre": "Reloj de arena del seguimiento", "rareza": "raro",
     "texto": "Tres días. Luego se llama."},
    {"clave": "linterna-del-codigo-viejo", "nombre": "Linterna del código viejo", "rareza": "raro",
     "texto": "Para las webs de 2014 que nadie se atreve a tocar."},
    {"clave": "sello-del-adelanto", "nombre": "Sello del adelanto", "rareza": "raro",
     "texto": "Nada empieza sin el 50 %."},
    {"clave": "mapa-de-la-isla", "nombre": "Mapa de la isla", "rareza": "raro",
     "texto": "Cada pueblo, un negocio con la web caducada."},
    # Epicas
    {"clave": "espada-del-no", "nombre": "Espada del no", "rareza": "epico",
     "texto": "Corta los proyectos que no llegan al suelo."},
    {"clave": "grimorio-de-automatizaciones", "nombre": "Grimorio de automatizaciones", "rareza": "epico",
     "texto": "Cada hechizo ahorra una hora para siempre."},
    {"clave": "cadena-del-mantenimiento", "nombre": "Cadena del mantenimiento", "rareza": "epico",
     "texto": "Treinta y cinco euros que vuelven cada mes."},
    {"clave": "ojo-del-pipeline", "nombre": "Ojo del pipeline", "rareza": "epico",
     "texto": "Ve qué oportunidad se enfría antes que tú."},
    {"clave": "yelmo-del-operador", "nombre": "Yelmo del operador", "rareza": "epico",
     "texto": "Pesa lo mismo que la constancia."},
    # Legendarias
    {"clave": "corazon-del-sistema", "nombre": "Corazón del Sistema", "rareza": "legendario",
     "texto": "Lo que te eligió el primer día."},
    {"clave": "trono-de-las-sombras", "nombre": "Trono de las sombras", "rareza": "legendario",
     "texto": "Desde aquí se cobra el recurrente sin levantarse."},
    {"clave": "capa-de-la-racha", "nombre": "Capa de la racha eterna", "rareza": "legendario",
     "texto": "Tejida con cada día que no fallaste."},
    {"clave": "corona-del-independiente", "nombre": "Corona del independiente", "rareza": "legendario",
     "texto": "Para el día en que los números permitan el salto."},
]
RELIQUIAS_POR_CLAVE = {r["clave"]: r for r in RELIQUIAS}


def reliquias_obtenidas() -> set[str]:
    return set(Logro.objects.filter(tipo=Logro.Tipo.RELIQUIA).values_list("clave", flat=True))


def reliquias_que_faltan(rareza: str) -> list[dict]:
    tengo = reliquias_obtenidas()
    return [r for r in RELIQUIAS if r["rareza"] == rareza and r["clave"] not in tengo]


def rareza_completa(rareza: str) -> bool:
    return not reliquias_que_faltan(rareza)


def coleccion() -> dict:
    """Las reliquias por rareza, con las que faltan ocultas."""
    fechas = dict(Logro.objects.filter(tipo=Logro.Tipo.RELIQUIA).values_list("clave", "fecha"))
    grupos = []
    for rareza, datos in RAREZAS.items():
        items = [{**r, "tengo": r["clave"] in fechas, "fecha": fechas.get(r["clave"])}
                 for r in RELIQUIAS if r["rareza"] == rareza]
        grupos.append({"rareza": rareza, **datos, "items": items,
                       "tengo": sum(1 for i in items if i["tengo"])})
    return {"grupos": grupos, "tengo": len(fechas), "total": len(RELIQUIAS)}


# --- Runas y llaves -------------------------------------------------------------------


def sumar_runas(n: int, fecha: dt.date, motivo: str = "runas") -> bool:
    """Suma runas y forja escudos con cada 5 (si caben). True si se forjo alguno."""
    from . import services

    ficha = Cazador.get()
    ficha.fragmentos += n
    forjado = False
    while (ficha.fragmentos >= services.FRAGMENTOS_POR_ESCUDO
           and services.escudos_disponibles() < services.MAX_ESCUDOS):
        ficha.fragmentos -= services.FRAGMENTOS_POR_ESCUDO
        Escudo.objects.create(motivo=f"Forjado con {motivo} ({fecha:%d/%m/%Y})", ganado=fecha)
        forjado = True
    ficha.save(update_fields=["fragmentos"])
    return forjado


def sumar_llaves(n: int = 1) -> int:
    ficha = Cazador.get()
    ficha.llaves += n
    ficha.save(update_fields=["llaves"])
    return ficha.llaves


# --- Ganar y abrir ------------------------------------------------------------------


def ganar(origen: str, fecha: dt.date, clave: str, rareza_minima: str = "comun",
          aviso: tuple[str, str] | None = None) -> Cofre:
    """Concede un cofre una sola vez por clave."""
    cofre, creado = Cofre.objects.get_or_create(
        clave=clave, defaults={"fecha": fecha, "origen": origen, "rareza_minima": rareza_minima})
    if creado and aviso:
        from . import services

        services.avisar(Aviso.Tipo.COFRE, aviso[0], aviso[1], clave=f"cofre-ganado:{clave}")
    return cofre


def _elegir_botin(rng: random.Random, rareza: str) -> str:
    from . import services

    opciones = list(BOTIN_POR_RAREZA[rareza])
    descartar = set()
    if not set(services.MARCOS) - services.marcos_desbloqueados():
        descartar.add("marco")
    if not reliquias_que_faltan(rareza):
        descartar.add("reliquia")
    opciones = [(t, p) for t, p in opciones if t not in descartar] or [("runas", 1)]
    return rng.choices([t for t, _ in opciones], weights=[p for _, p in opciones], k=1)[0]


@transaction.atomic
def abrir(cofre: Cofre, fecha: dt.date | None = None, rng: random.Random | None = None,
          botin: str | None = None) -> Cofre | None:
    """Abre el cofre y reparte el botin. None si ya estaba abierto."""
    from progression import services as progression

    from . import services

    fecha = fecha or timezone.localdate()
    rng = rng or random.Random()
    cofre = Cofre.objects.select_for_update().filter(pk=cofre.pk, abierto=False).first()
    if cofre is None:
        return None

    rareza = tirar_rareza(rng, progression.racha_actual(fecha), cofre.rareza_minima or "comun")
    tipo = botin or _elegir_botin(rng, rareza)

    if tipo == "codice":
        maxima = apps.get_model("wisdom", "Maxim").objects.order_by("?").first()
        if maxima is None:
            tipo = "runas"
        else:
            cofre.titulo = f"Página del Códice · {maxima.titulo}"
            cofre.texto = maxima.texto
    if tipo == "escudo":
        if services.escudos_disponibles() < services.MAX_ESCUDOS:
            Escudo.objects.create(motivo=f"Cofre legendario ({fecha:%d/%m/%Y})", ganado=fecha)
            cofre.titulo = "Escudo de racha"
            cofre.texto = "Listo para salvar un día fallado sin romper la cadena."
        else:
            tipo = "llave"
    if tipo == "reliquia":
        faltan = reliquias_que_faltan(rareza)
        if faltan:
            reliquia = rng.choice(faltan)
            Logro.objects.get_or_create(tipo=Logro.Tipo.RELIQUIA, clave=reliquia["clave"],
                                        defaults={"fecha": fecha})
            cofre.titulo = f"Reliquia · {reliquia['nombre']}"
            cofre.texto = reliquia["texto"]
            if rareza_completa(rareza):
                cofre.texto += f" Colección {RAREZAS[rareza]['nombre'].lower()} completa."
        else:
            tipo = "runas"
    if tipo == "marco":
        libres = sorted(set(services.MARCOS) - services.marcos_desbloqueados())
        if libres:
            clave = rng.choice(libres)
            Logro.objects.get_or_create(tipo=Logro.Tipo.MARCO, clave=clave)
            cofre.titulo = f"Marco «{services.MARCOS[clave]['nombre']}»"
            cofre.texto = "Nuevo marco para tu ventana de Estado. Equípalo allí."
        else:
            tipo = "runas"
    if tipo == "llave":
        total = sumar_llaves(1)
        cofre.titulo = "Llave de portal"
        cofre.texto = (f"Tienes {total}. Úsala para entrar en un segundo portal de la semana "
                       "cuando el tuyo esté cerrado.")
    if tipo == "runas":
        n = RUNAS_POR_RAREZA[rareza]
        forjado = sumar_runas(n, fecha)
        ficha = Cazador.get()
        cofre.titulo = f"{n} runa{'s' if n > 1 else ''}"
        cofre.texto = (
            "Las runas se han forjado en un escudo de racha." if forjado else
            f"Llevas {ficha.fragmentos}/{services.FRAGMENTOS_POR_ESCUDO}. "
            f"Con {services.FRAGMENTOS_POR_ESCUDO} se forja un escudo de racha."
        )

    cofre.tipo = tipo
    cofre.rareza = rareza
    cofre.abierto = True
    cofre.save()
    services.revisar_logros(fecha)
    return cofre


def pendientes() -> list[Cofre]:
    """Cofres de semana y de portal sin abrir (el diario se pinta aparte)."""
    return list(Cofre.objects.filter(abierto=False).exclude(origen=Cofre.Origen.DIARIO)
                .order_by("fecha", "pk"))


def resumen() -> dict:
    """Cofres abiertos por rareza, para Estado."""
    abiertos = Cofre.objects.filter(abierto=True)
    return {
        "total": abiertos.count(),
        "por_rareza": [{"rareza": r, **d, "n": abiertos.filter(rareza=r).count()}
                       for r, d in RAREZAS.items()],
    }
