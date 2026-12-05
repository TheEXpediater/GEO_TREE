# Archived mobile builds

Archived on 2026-11-23 during the VANE.apk delivery. Files were **moved, not deleted**; each was
verified readable before the move. Restore with `mv` from this folder.

| File | Bytes | versionCode / versionName | Signature | SHA-256 |
|---|---:|---|---|---|
| `vane_v18.apk` | 227,894,761 | 39 / `0.8.5+local.22.experimental.model.20` | verified (071b9904…) | `c61b8ec8b6ac590ee13d78797e718182ea05a6c4dc32832f066973033bd4d066` |
| `vane_v18.backup-20261123-005735.apk` | 227,110,233 | 16 / `0.8.5` | verified (071b9904…) | `80041457602cc3da8e0d57462363de592939a8dbe8d4deb46fba295d64aafd73` |
| `vane_v18.backup-20261123-010629.apk` | 227,895,701 | 16 / `0.8.5` | verified (071b9904…) | `bc4aca1ff502bb0848fb3faaaad2da503824c86d999cf71adb838d86805cb21f` |
| `vane_v20.apk` | 215,261,227 | 38 / `0.8.5+local.22.experimental.model.20` | verified (071b9904…) | `f496a3ee46ccb301eee853f056da105b610106fe46a114ce51680fae941a0087` |
| `geotree-0.8.5-v15.zip` | 139,199,891 | v15 source/build archive | archive integrity OK (`unzip -t`) | `6c591125e3c39fa985302a4341a7d9f99c2ecc86d7dd9150c8878a31c940887f` |
| `VANE-v41.apk` | 226,482,413 | 41 / `0.8.5` (pre-UI-refinement release) | verified (071b9904…) | `144f798b3fb6d5f50be22fbbec3a91a519e6855453a6c799454c1a0073a7731f` |
| `VANE-v42.apk` | 226,498,797 | 42 / `0.8.5` (UI revision, pre-help-confirmation) | verified (071b9904…) | `df8d9003eaf6e5f72c0d22c44fcccb39a6244e1905c62b8410fb149a5fd80bb1` |

The current deliverable stays at the repository root as `VANE.apk`. These older artifacts remain
available for rollback and were not modified.

## Removed from Git on 2026-12-05

`geotree-0.8.5-v15.zip` (139,199,891 bytes) was rejected by GitHub as larger than its 100 MB file
limit, so it was removed from the repository and from the pending commit. The verified copy is at
`C:\CAPSTONE_PROJECT_ARCHIVE\root-cleanup-20261205\artifacts\geotree-0.8.5-v15.zip` with the same
SHA-256 `6c591125e3c39fa985302a4341a7d9f99c2ecc86d7dd9150c8878a31c940887f`.

`VANE_Final_UI_Server_Repair_Codex_Pack.zip` was also archived there, under
`design-kits/root-files/`. The remaining `.apk` files in this folder are kept locally for rollback
and are excluded from Git by `.gitignore`.
