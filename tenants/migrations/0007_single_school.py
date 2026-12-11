# One school per installation: removes plans, subscriptions, payments to the
# platform and school sign-up requests, and the subscription, trial, owner and
# custom-domain fields on the school record. Also drops the old public
# website's table (the public_site app has been removed).

import tenants.models
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tenants", "0006_alter_tenant_owner"),
        # Coupons and plan changes there point at Plan; remove them first.
        ("saas_admin", "0002_remove_platform_models"),
    ]

    operations = [
        migrations.RunSQL(
            "DROP TABLE IF EXISTS public_site_sitesettings",
            reverse_sql=migrations.RunSQL.noop,
        ),
        migrations.DeleteModel(name="SubscriptionPayment"),
        migrations.DeleteModel(name="Subscription"),
        migrations.DeleteModel(name="SchoolRegistration"),
        migrations.RemoveField(model_name="tenant", name="plan"),
        migrations.DeleteModel(name="Plan"),
        migrations.RemoveField(model_name="tenant", name="owner"),
        migrations.RemoveField(model_name="tenant", name="owner_name"),
        migrations.RemoveField(model_name="tenant", name="owner_email"),
        migrations.RemoveField(model_name="tenant", name="custom_domain"),
        migrations.RemoveField(model_name="tenant", name="billing_cycle"),
        migrations.RemoveField(model_name="tenant", name="status"),
        migrations.RemoveField(model_name="tenant", name="trial_ends"),
        migrations.RemoveField(model_name="tenant", name="activated_at"),
        migrations.RemoveField(model_name="tenant", name="paystack_subaccount_code"),
        migrations.RemoveField(model_name="tenant", name="trial_reminder_7d_sent"),
        migrations.RemoveField(model_name="tenant", name="trial_reminder_3d_sent"),
        migrations.AlterModelOptions(
            name="tenant",
            options={
                "ordering": ["created_at"],
                "verbose_name": "school",
                "verbose_name_plural": "school",
            },
        ),
        migrations.AlterField(
            model_name="tenant",
            name="email",
            field=models.EmailField(help_text="The school's main email address", max_length=254),
        ),
        migrations.AlterField(
            model_name="tenant",
            name="subdomain",
            field=models.CharField(
                help_text="Short lowercase code for the school, e.g. 'sunshine'. Used in file names and calendar feeds.",
                max_length=50,
                unique=True,
                validators=[tenants.models._slug_validator],
                verbose_name="short code",
            ),
        ),
    ]
