from django.db import migrations


def rename_branches(apps, schema_editor):
    branches = apps.get_model("scheduling", "Branch").objects.using(schema_editor.connection.alias)
    for name in ("Центр", "Парк"):
        branches.filter(name__in=[f"{name} (demo)", f"{name} (демо)"]).update(name=name)


class Migration(migrations.Migration):
    dependencies = [("scheduling", "0009_protect_shift_attendance")]
    operations = [migrations.RunPython(rename_branches, migrations.RunPython.noop)]
