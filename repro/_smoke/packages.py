from importlib.metadata import version

import django
import fastapi
import sqlalchemy

from _banner import banner

banner()

print(f"django {django.get_version()}")
print(f"sqlalchemy {sqlalchemy.__version__}")
print(f"fastapi {fastapi.__version__}")
assert version("Django") == django.get_version()
