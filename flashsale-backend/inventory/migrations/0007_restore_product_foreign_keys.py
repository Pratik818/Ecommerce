from django.db import migrations


def restore_product_foreign_keys(apps, schema_editor):
    # MySQL ignored the original foreign keys on tables created with MyISAM.
    # Fresh InnoDB databases already have both constraints.
    connection = schema_editor.connection
    if connection.vendor != "mysql":
        return

    for table in ("inventory_inventory", "inventory_reservation"):
        with connection.cursor() as cursor:
            constraints = connection.introspection.get_constraints(cursor, table)
        if any(
            constraint["columns"] == ["product_id"]
            and constraint["foreign_key"] == ("inventory_product", "id")
            for constraint in constraints.values()
        ):
            continue
        schema_editor.execute(
            f"ALTER TABLE `{table}` ADD CONSTRAINT `{table}_product_fk` "
            "FOREIGN KEY (`product_id`) REFERENCES `inventory_product` (`id`)"
        )


class Migration(migrations.Migration):
    # MySQL cannot execute ALTER TABLE inside Django's RunPython transaction.
    atomic = False
    dependencies = [("inventory", "0006_scope_reservation_keys_to_users")]

    # Both relationships already exist in Django's migration state.
    operations = [
        migrations.RunPython(restore_product_foreign_keys, migrations.RunPython.noop)
    ]
