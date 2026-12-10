import os, sys
from datetime import datetime, timezone

sys.path.insert(0, "/app")
from pymongo import MongoClient
from app.auth import roles
from app.auth.security import hash_password
from app.config import load_settings, local_mongo_uri
from app.database.mongo import USERS

settings = load_settings()
assert settings.environment == "development", settings.environment
assert local_mongo_uri(settings.mongo_uri), settings.mongo_uri
assert settings.mongo_database == "geo_tree", settings.mongo_database

pw = os.environ.get("NEW_PW")
if not pw or len(pw) < 10:
    raise SystemExit("NEW_PW must be set and at least 10 chars")

client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=5000, tz_aware=True)
client.admin.command("ping")
db = client[settings.mongo_database]
coll = db[USERS]

now = datetime.now(timezone.utc)
ph = hash_password(pw)

targets = [
    ("admin@gmail.com", roles.ADMIN),
    ("user@gmail.com", roles.FIELD_TESTER),
]
for email, role in targets:
    existing = coll.find_one({"email": email})
    if existing is None:
        raise SystemExit(f"missing account: {email}")
    result = coll.update_one(
        {"_id": existing["_id"], "password_hash": existing["password_hash"]},
        {"$set": {
            "password_hash": ph,
            "password_changed_at": now,
            "active": True,
            "role": role,
            "updated_at": now,
            "updated_by": "fix_local_login_credentials",
        }},
    )
    if result.matched_count != 1:
        raise SystemExit(f"concurrent change for {email}")
    print(f"UPDATED {email} -> {role} (modified={result.modified_count})")

sa = coll.find_one({"email": "superadmin@gmail.com"})
print(f"SUPERADMIN left untouched: role={sa.get('role')} active={sa.get('active')}")
client.close()
print("done")
