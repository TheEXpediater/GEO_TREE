## Local model training console

This console uses the local Docker MongoDB and a separate `geo_tree_model_console` database. Its dataset files, immutable snapshots, model artifacts, and APK outputs use the `geo_tree_model_console_data` volume at `/app/local_console_data` inside the backend container. It never writes to Atlas or Render. The console API requires a local administrator login.

Start Docker Desktop, then run from the repository root:

```powershell
.\scripts\start-local-model-console.ps1
```

Open **http://localhost:5173**. The API is **http://localhost:8000** and local MongoDB defaults to **localhost:27018** (the startup script prints the configured binding). The script builds and starts the `mongodb`, `backend`, `web`, and internal `apk-builder` Compose services. Browser, API, and Mongo ports bind to loopback; the APK builder uses internal port 8020 and is not published. The local development seed account is created only when its configured email is absent; startup does not reset an existing password.

### Sign-in and password recovery

The web console uses the existing GEO Tree administrator login. Accounts are in the local backend authentication database `geo_tree`, collection `users`; console datasets and model metadata are in `geo_tree_model_console`, which does not have a separate account collection. Sign in with the email and password of an existing active account. Dataset curation is available to Admins, but training runs, model approval, APK builds and release downloads require a **Super Admin** (the same rule as the production web administration). The development seed account is created only when its configured email is absent; it never resets an existing account's password. In this checkout, `admin@gmail.com` exists as an active Admin, but its saved password hash does not match the configured seed password.

If you do not know that account's current password, explicitly reset its password in the interactive terminal:

```powershell
docker compose exec backend python scripts/reset_local_admin_password.py --email admin@gmail.com
```

The command asks you to type the account email to confirm, then prompts twice for a new password without echoing it. Use at least 10 characters and no more than 72 UTF-8 bytes (bcrypt's input limit). It requires the local development Compose configuration, refuses Atlas or any non-local MongoDB URI, and targets only an existing active Admin or Super Admin account in `geo_tree.users`. It will not create an account, change a Field Tester, or touch the console metadata database. It changes the bcrypt hash and password-change timestamp only when you run it; it is never called during startup. Then sign in at **http://localhost:5173** with `admin@gmail.com` and the new password.

Persistent Compose volumes:

- `geo_tree_mongodb_data`: local MongoDB, including the production-shaped local `geo_tree` database and the separate console metadata database.
- `geo_tree_model_console_data`: uploaded console images, thumbnails, snapshots, candidate model files, APKs, and build logs; the backend path is `/app/local_console_data`.
- `geo_tree_ai_data`: existing classifier data, DINOv2 cache and AI artifacts; the console copies the old dataset into its own database and marks those copies as training-only provenance.
- `geo_tree_uploads` and `geo_tree_dataset_archives`: existing local backend uploads and staged classifier archives.
- `geo_tree_gradle_cache` and `geo_tree_android_sdk`: APK builder Gradle cache and Android SDK.

`docker compose down` keeps these volumes. Do not use `docker compose down -v` unless you intend to erase the local database and artifacts. Back up the Mongo database and `geo_tree_model_console_data` together so metadata still points to the matching files; restore both before starting Compose. Keep backups outside Git. APKs are local build outputs and are not copied into the source tree.

Release APK builds use the existing distribution signer outside the repository. The startup script auto-detects `C:\Users\<you>\GeoTreeSigning\geotree-distribution-signing.properties` and mounts that directory read-only; set `GEO_TREE_SIGNING_DIR` in `.env` for another location. The build runs the existing Android Gradle release tasks in an isolated temporary copy, validates the Render production URL, application ID, model asset checksums and distribution certificate, then saves a versioned APK under `/app/local_console_data/builds/`. It never changes the checked-in model assets or publishes the APK.

Dataset snapshots require all three canonical classes and adequate, separate train, validation, and test capture groups. Images copied from the current training library are explicitly blocked from being treated as independent test evidence. Evaluation results are generated only from the snapshot's held-out test images; if the local library does not contain a valid test split, the console will not report candidate test scores or allow approval.
