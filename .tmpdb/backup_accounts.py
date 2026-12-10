import json, os, sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, "/app")
from bson import json_util
from pymongo import MongoClient
from app.config import load_settings, local_mongo_uri
from app.database.mongo import USERS

settings = load_settings()
assert settings.environment == "development", settings.environment
assert local_mongo_uri(settings.mongo_uri), settings.mongo_uri
assert settings.mongo_database == "geo_tree", settings.mongo_database

client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=5000, tz_aware=True)
client.admin.command("ping")
db = client[settings.mongo_database]
coll = db[USERS]

emails = ["admin@gmail.com", "user@gmail.com"]
docs = []
for email in emails:
    d = coll.find_one({"email": email})
    if d is None:
        raise SystemExit(f"missing account: {email}")
    docs.append(d)

stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
backup_dir = Path("/app/uploads/local-user-backups")
backup_dir.mkdir(parents=True, exist_ok=True)
backup_path = backup_dir / f"geo_tree_admin_user_backup_{stamp}.json"
backup_path.write_text(json_util.dumps(docs, indent=2) + "\n", encoding="utf-8")
print(f"BACKUP_PATH={backup_path}")
print(f"BACKED_UP={len(docs)}")
for d in docs:
    print(f"  {d['email']} _id={d['_id']} role={d.get('role')} active={d.get('active')}")
client.close()
