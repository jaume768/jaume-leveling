"""Cofres con rareza, reliquias, llaves y los portales nuevos (rojo, dorado)."""
import datetime as dt
import random
from decimal import Decimal

import pytest
from django.urls import reverse

from cazador import cofres, portales, services
from cazador.models import Cazador, Cofre, Logro, Portal
from cazador.tests import LUNES, MARTES, SABADO, _accion

JUEVES = LUNES + dt.timedelta(days=3)
VIERNES = LUNES + dt.timedelta(days=4)


class Fija(random.Random):
    """Siempre la primera opcion: la rareza mas baja posible y el primer botin."""

    def choices(self, poblacion, weights=None, k=1):
        return [poblacion[0]]

    def choice(self, secuencia):
        return secuencia[0]


@pytest.mark.django_db
class TestRareza:
    def test_la_racha_mejora_las_probabilidades(self):
        sin_racha = cofres.pesos_de_rareza(0)
        con_racha = cofres.pesos_de_rareza(15)
        assert con_racha[0] < sin_racha[0]
        assert con_racha[3] > sin_racha[3]
        assert cofres.pesos_de_rareza(5) == cofres.PESOS_RAREZA[1][1]

    def test_nunca_baja_del_minimo(self):
        assert cofres.tirar_rareza(Fija(), 0, "epico") == "epico"
        assert cofres.tirar_rareza(Fija(), 0) == "comun"

    def test_subir_rareza_se_queda_en_legendario(self):
        assert cofres.subir_rareza("raro") == "epico"
        assert cofres.subir_rareza("legendario") == "legendario"

    def test_un_cofre_legendario_sale_legendario(self):
        cofre = cofres.ganar(Cofre.Origen.PORTAL, LUNES, "portal:x", "legendario")
        abierto = cofres.abrir(cofre, LUNES, Fija())
        assert abierto.rareza == "legendario"
        assert abierto.tipo == "escudo"
        assert services.escudos_disponibles() == 1

    def test_ganar_es_idempotente(self):
        cofres.ganar(Cofre.Origen.SEMANAL, SABADO, "semana:a", "raro")
        cofres.ganar(Cofre.Origen.SEMANAL, SABADO, "semana:a", "raro")
        assert Cofre.objects.filter(clave="semana:a").count() == 1


@pytest.mark.django_db
class TestReliquias:
    def test_la_reliquia_queda_en_la_coleccion(self):
        cofre = Cofre.objects.create(fecha=LUNES)
        abierto = services.abrir_cofre(LUNES, rng=Fija(), botin="reliquia")
        assert abierto.tipo == "reliquia"
        assert Logro.objects.filter(tipo=Logro.Tipo.RELIQUIA).count() == 1
        assert cofres.coleccion()["tengo"] == 1
        assert cofre.pk == abierto.pk

    def test_sin_reliquias_de_esa_rareza_salen_runas(self):
        for r in cofres.RELIQUIAS:
            if r["rareza"] == "comun":
                Logro.objects.create(tipo=Logro.Tipo.RELIQUIA, clave=r["clave"])
        Cofre.objects.create(fecha=LUNES)
        abierto = services.abrir_cofre(LUNES, rng=Fija(), botin="reliquia")
        assert abierto.tipo == "runas"
        assert Cazador.get().fragmentos == 1

    def test_las_claves_son_unicas_y_hay_de_cada_rareza(self):
        claves = [r["clave"] for r in cofres.RELIQUIAS]
        assert len(claves) == len(set(claves))
        assert {r["rareza"] for r in cofres.RELIQUIAS} == set(cofres.RAREZAS)


@pytest.mark.django_db
class TestLlaves:
    def test_la_llave_suma_y_abre_un_segundo_portal(self):
        cofre = Cofre.objects.create(fecha=LUNES)
        services.abrir_cofre(LUNES, rng=Fija(), botin="llave")
        cofre.refresh_from_db()
        assert cofre.tipo == "llave"
        assert Cazador.get().llaves == 1

        ofrecidos = portales.abrir_portales(LUNES)
        portales.entrar(ofrecidos[0].pk, LUNES)
        with pytest.raises(ValueError):  # el primero sigue en curso
            portales.usar_llave(ofrecidos[1].pk, LUNES)
        Portal.objects.filter(pk=ofrecidos[0].pk).update(estado=Portal.Estado.SUPERADO)
        segundo = portales.usar_llave(ofrecidos[1].pk, LUNES)
        assert segundo.con_llave
        assert segundo.estado in (Portal.Estado.ABIERTO, Portal.Estado.SUPERADO)
        assert Cazador.get().llaves == 0

    def test_sin_llaves_no_se_entra(self):
        ofrecidos = portales.abrir_portales(LUNES)
        portales.entrar(ofrecidos[0].pk, LUNES)
        Portal.objects.filter(pk=ofrecidos[0].pk).update(estado=Portal.Estado.SUPERADO)
        with pytest.raises(ValueError):
            portales.usar_llave(ofrecidos[1].pk, LUNES)


@pytest.mark.django_db
class TestCofresDeSemanaYPortal:
    def test_la_semana_perfecta_da_cofre_raro(self):
        for dia in (LUNES, MARTES, JUEVES, VIERNES, SABADO):
            _accion(dia)
        services.cerrar_dia(SABADO)
        cofre = Cofre.objects.get(origen=Cofre.Origen.SEMANAL)
        assert cofre.rareza_minima == "raro"
        assert cofre in cofres.pendientes()

    def test_superar_un_portal_da_cofre_segun_dificultad(self):
        portal = Portal.objects.create(lunes=LUNES, dificultad="C", tipo="racha", titulo="t",
                                       descripcion="d", objetivo=1, estado=Portal.Estado.ABIERTO,
                                       variante=Portal.Variante.DORADO)
        _accion(LUNES)
        portales.revisar(LUNES)
        cofre = Cofre.objects.get(clave=f"portal:{portal.pk}")
        assert cofre.rareza_minima == "epico"  # C es raro y el dorado sube uno
        assert Cazador.get().fragmentos == 2

    def test_el_cofre_extra_se_abre_por_su_vista(self, client):
        cofre = cofres.ganar(Cofre.Origen.PORTAL, LUNES, "portal:v", "raro")
        r = client.post(reverse("cazador:abrir_cofre_pk", args=[cofre.pk]))
        assert r.status_code == 200
        cofre.refresh_from_db()
        assert cofre.abierto and cofre.rareza in ("raro", "epico", "legendario")


@pytest.mark.django_db
class TestPortalesNuevos:
    def test_hay_dieciocho_tipos_y_todos_se_miden(self):
        assert len(portales.TIPOS) == 18
        for tipo in portales.TIPOS:
            p = Portal(lunes=LUNES, dificultad="E", tipo=tipo, objetivo=1)
            assert portales.progreso(p) >= 0

    def test_el_portal_rojo_pide_uno_y_medio(self):
        assert portales.objetivo_para("contactos", "S") == 15
        assert portales.objetivo_para("xp", "S") == 1275

    def test_el_portal_del_oro_suma_euros(self):
        from business.models import Client, Invoice

        cliente = Client.objects.create(nombre="X")
        Invoice.objects.create(client=cliente, concepto="web", importe=Decimal("350"),
                               vencimiento=LUNES, cobrada=True, fecha_cobro=MARTES)
        p = Portal(lunes=LUNES, dificultad="E", tipo="oro", objetivo=300)
        assert portales.progreso(p) == 350

    def test_alguna_semana_sale_un_portal_rojo_y_otra_uno_dorado(self):
        variantes = set()
        for semana in range(40):
            lunes = LUNES + dt.timedelta(weeks=semana)
            variantes |= {p.variante for p in portales.abrir_portales(lunes)}
        assert Portal.Variante.ROJO in variantes
        assert Portal.Variante.DORADO in variantes
        rojo = Portal.objects.filter(variante=Portal.Variante.ROJO).first()
        assert rojo.dificultad == "S"

    def test_estado_muestra_las_reliquias(self, client):
        contenido = client.get(reverse("core:personaje")).content.decode()
        assert "Reliquias" in contenido
