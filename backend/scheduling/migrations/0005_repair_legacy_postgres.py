"""Reconcile PostgreSQL volumes initialized before 0001_initial was rewritten."""
from django.db import migrations


def repair_legacy_schema(apps, editor):
    connection = editor.connection
    if connection.vendor != "postgresql":
        return

    user = apps.get_model("scheduling", "User")
    tables = set(connection.introspection.table_names())
    for field in user._meta.local_many_to_many:
        through = field.remote_field.through
        if through._meta.db_table not in tables:
            editor.create_model(through)

    with connection.cursor() as cursor:
        schema = connection.introspection
        columns = {col.name for col in schema.get_table_description(cursor, "scheduling_shift")}
        if "status" in columns and "is_published" not in columns:
            editor.execute("ALTER TABLE scheduling_shift RENAME COLUMN status TO is_published")

        for col in schema.get_table_description(cursor, "scheduling_user"):
            if col.name == "dend" and not col.null_ok:
                editor.execute("ALTER TABLE scheduling_user ALTER COLUMN dend DROP NOT NULL")

        constraints = schema.get_constraints(cursor, "django_admin_log")
        for name, constraint in constraints.items():
            if constraint["columns"] == ["user_id"] and constraint["foreign_key"] == ("auth_user", "id"):
                migrate_admin_log(cursor, editor, name)


def migrate_admin_log(cursor, editor, constraint_name):
    # Numeric IDs in the two account tables belong to different people.
    editor.execute("LOCK TABLE django_admin_log, scheduling_user, auth_user IN SHARE ROW EXCLUSIVE MODE")
    cursor.execute("""
        SELECT EXISTS (
            SELECT 1 FROM auth_user a LEFT JOIN scheduling_user s ON s.login = a.username
            WHERE s.id IS NOT NULL OR length(a.username) > 50 OR NOT a.is_staff
        )
    """)
    if cursor.fetchone()[0]:
        raise RuntimeError("Legacy auth accounts require an explicit login/role mapping before migration.")

    editor.execute("""
        INSERT INTO scheduling_user
            (login, password, last_login, is_active, is_staff, is_superuser,
             fam, name, otch, phonenumber, role, dbegin)
        SELECT username, password, last_login, is_active, is_staff, is_superuser,
               '', '', '', '', NULL, NULL
        FROM auth_user
    """)
    for relation, target_id in (("groups", "group_id"), ("user_permissions", "permission_id")):
        editor.execute(f"""
            INSERT INTO scheduling_user_{relation} (user_id, {target_id})
            SELECT s.id, membership.{target_id}
            FROM auth_user_{relation} membership
            JOIN auth_user a ON a.id = membership.user_id
            JOIN scheduling_user s ON s.login = a.username
        """)

    editor.execute("ALTER TABLE django_admin_log DROP CONSTRAINT " + editor.quote_name(constraint_name))
    editor.execute("""
        UPDATE django_admin_log log SET user_id = s.id
        FROM auth_user a JOIN scheduling_user s ON s.login = a.username
        WHERE log.user_id = a.id
    """)
    editor.execute("""
        ALTER TABLE django_admin_log ADD CONSTRAINT admin_log_scheduler_user_fk
        FOREIGN KEY (user_id) REFERENCES scheduling_user(id) DEFERRABLE INITIALLY DEFERRED
    """)


class Migration(migrations.Migration):
    dependencies = [
        ("admin", "0003_logentry_add_action_flag_choices"),
        ("scheduling", "0004_account_invariants"),
    ]
    operations = [migrations.RunPython(repair_legacy_schema)]
