from django.db import migrations

NOMBRES = {
    "proyecto-por-debajo-del-suelo": ("Aceptar un proyecto por debajo de 1.500 €",
                                      "Aceptar un proyecto por debajo de 350 €"),
    "proyecto-cerrado": ("Contrato de proyecto cerrado (1.500 € o más)",
                         "Contrato de proyecto cerrado (350 € o más)"),
}


def renombrar(apps, schema_editor, nuevo=True):
    XPRule = apps.get_model("progression", "XPRule")
    for slug, (viejo, actual) in NOMBRES.items():
        XPRule.objects.filter(accion_slug=slug).update(nombre=actual if nuevo else viejo)


class Migration(migrations.Migration):
    """El suelo de precio bajo a 350 EUR (25-11-2026): los nombres de las reglas lo dicen."""

    dependencies = [("progression", "0007_xpevent_fuera_de_techo")]

    operations = [
        migrations.RunPython(renombrar, lambda a, s: renombrar(a, s, nuevo=False)),
    ]
