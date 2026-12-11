# One school per installation: removes the multi-school platform tables
# (usage, add-ons, coupons, agents, referrals and credit, plan changes,
# custom domains, health scores, feature flags, support tickets, platform
# notices, offboarding and impersonation). Each model that others point at is
# deleted after the models pointing at it.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("saas_admin", "0001_initial"),
    ]

    operations = [
        migrations.DeleteModel(name="NoticeDismissal"),
        migrations.DeleteModel(name="Notice"),
        migrations.DeleteModel(name="Impersonation"),
        migrations.DeleteModel(name="TicketMessage"),
        migrations.DeleteModel(name="Ticket"),
        migrations.DeleteModel(name="TenantFlag"),
        migrations.DeleteModel(name="FeatureFlag"),
        migrations.DeleteModel(name="HealthScore"),
        migrations.DeleteModel(name="DomainRequest"),
        migrations.DeleteModel(name="PlanChange"),
        migrations.DeleteModel(name="PaymentHook"),
        migrations.DeleteModel(name="Commission"),
        migrations.DeleteModel(name="CreditEntry"),
        migrations.DeleteModel(name="Account"),
        migrations.DeleteModel(name="Agent"),
        migrations.DeleteModel(name="CouponRedemption"),
        migrations.DeleteModel(name="Coupon"),
        migrations.DeleteModel(name="TenantAddOn"),
        migrations.DeleteModel(name="AddOn"),
        migrations.DeleteModel(name="UsageSnapshot"),
        migrations.DeleteModel(name="Offboarding"),
        migrations.AlterField(
            model_name="branding",
            name="brand_name",
            field=models.CharField(
                blank=True,
                help_text='Shown in the portal instead of "Techmiary"',
                max_length=80,
            ),
        ),
    ]
