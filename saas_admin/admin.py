from django.contrib import admin

from .models import Article, Campus, Tour

# Help articles and product tours are edited here (or seeded with
# `python manage.py seed_help`).
admin.site.register([Article, Tour, Campus])
