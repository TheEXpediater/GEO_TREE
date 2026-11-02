## Local model training console

This console uses the local Docker MongoDB and a separate `geo_tree_model_console` database. Its dataset files, immutable snapshots, model artifacts, and APK outputs use the `geo_tree_model_console_data` volume at `/app/local_console_data` inside the backend container. It never writes to Atlas or Render. The console API requires a local administrator login.

Start Docker Desktop, then run from the repository root:

```powershell
.\scripts\start-local-model-console.ps1
```

Open **http://localhost:5173**. The API is **http://localhost:8000** and local MongoDB defaults to **localhost:27018** (the startup script prints the configured binding). The script builds and starts the `mongodb`, `backend`, `web`, and internal `apk-builder` Compose services. Browser, API, and Mongo ports bind to loopback; the APK builder uses internal port 8020 and is not published. The local development admin defaults to `admin@gmail.com` / `admin123` only when no admin exists yet; startup does not reset an existing password.

Persistent Compose volumes:

- `geo_tree_mongodb_data`: local MongoDB, including the production-shaped local `geo_tree` database and the separate console metadata database.
- `geo_tree_model_console_data`: uploaded console images, thumbnails, snapshots, candidate model files, APKs, and build logs; the backend path is `/app/local_console_data`.
- `geo_tree_ai_data`: existing classifier data, DINOv2 cache and AI artifacts; the console copies the old dataset into its own database and marks those copies as training-only provenance.
- `geo_tree_uploads` and `geo_tree_dataset_archives`: existing local backend uploads and staged classifier archives.
- `geo_tree_gradle_cache` and `geo_tree_android_sdk`: APK builder Gradle cache and Android SDK.

`docker compose down` keeps these volumes. Do not use `docker compose down -v` unless you intend to erase the local database and artifacts. Back up the Mongo database and `geo_tree_model_console_data` together so metadata still points to the matching files; restore both before starting Compose. Keep backups outside Git. APKs are local build outputs and are not copied into the source tree.

Release APK builds use the existing distribution signer outside the repository. The startup script auto-detects `C:\Users\<you>\GeoTreeSigning\geotree-distribution-signing.properties` and mounts that directory read-only; set `GEO_TREE_SIGNING_DIR` in `.env` for another location. The build runs the existing Android Gradle release tasks in an isolated temporary copy, validates the Render production URL, application ID, model asset checksums and distribution certificate, then saves a versioned APK under `/app/local_console_data/builds/`. It never changes the checked-in model assets or publishes the APK.

Dataset snapshots require all three canonical classes and adequate, separate train, validation, and test capture groups. Images copied from the current training library are explicitly blocked from being treated as independent test evidence. Evaluation results are generated only from the snapshot's held-out test images; if the local library does not contain a valid test split, the console will not report candidate test scores or allow approval.
