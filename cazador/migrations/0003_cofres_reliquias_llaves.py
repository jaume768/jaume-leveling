from django.db import migrations, models


def rellenar_claves(apps, schema_editor):
    """Los cofres que ya existen son todos diarios: les da su clave de dia."""
    Cofre = apps.get_model("cazador", "Cofre")
    for cofre in Cofre.objects.all():
        cofre.clave = f"dia:{cofre.fecha.isoformat()}"
        if cofre.abierto and not cofre.rareza:
            cofre.rareza = "comun"
        cofre.save(update_fields=["clave", "rareza"])


class Migration(migrations.Migration):

    dependencies = [
        ("cazador", "0002_hitoatributo_portal"),
    ]

    operations = [
        migrations.AddField(
            model_name="cazador",
            name="llaves",
            field=models.PositiveSmallIntegerField(default=0, verbose_name="llaves de portal"),
        ),
        migrations.AlterField(
            model_name="logro",
            name="tipo",
            field=models.CharField(
                choices=[("TITULO", "Titulo"), ("HABILIDAD", "Habilidad"), ("MARCO", "Marco"),
                         ("RELIQUIA", "Reliquia")],
                max_length=12, verbose_name="tipo"),
        ),
        migrations.AlterField(
            model_name="cofre",
            name="fecha",
            field=models.DateField(verbose_name="fecha"),
        ),
        migrations.AddField(
            model_name="cofre",
            name="origen",
            field=models.CharField(
                choices=[("DIARIO", "Cofre diario"), ("SEMANAL", "Cofre de la semana perfecta"),
                         ("PORTAL", "Cofre de portal")],
                default="DIARIO", max_length=8, verbose_name="origen"),
        ),
        migrations.AddField(
            model_name="cofre",
            name="rareza_minima",
            field=models.CharField(default="comun", max_length=10, verbose_name="rareza minima"),
        ),
        migrations.AddField(
            model_name="cofre",
            name="rareza",
            field=models.CharField(blank=True, max_length=10, verbose_name="rareza"),
        ),
        migrations.AddField(
            model_name="cofre",
            name="clave",
            field=models.CharField(blank=True, max_length=40, null=True, unique=True, verbose_name="clave"),
        ),
        migrations.AlterModelOptions(
            name="cofre",
            options={"ordering": ["-fecha", "-pk"], "verbose_name": "cofre", "verbose_name_plural": "cofres"},
        ),
        migrations.RunPython(rellenar_claves, migrations.RunPython.noop),
        migrations.AddField(
            model_name="portal",
            name="variante",
            field=models.CharField(
                choices=[("NORMAL", "Normal"), ("ROJO", "Portal rojo"), ("DORADO", "Portal dorado")],
                default="NORMAL", max_length=8, verbose_name="variante"),
        ),
        migrations.AddField(
            model_name="portal",
            name="con_llave",
            field=models.BooleanField(default=False, verbose_name="abierto con llave"),
        ),
    ]
