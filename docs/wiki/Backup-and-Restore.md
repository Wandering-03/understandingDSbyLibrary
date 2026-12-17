# Backup and Restore

The application includes a **Backup & restore** page in the main navigation.

## Create a backup
Choose **Create backup now**. The application writes a timestamped ZIP archive under `backups/`. It includes a manifest and the five JSON data files: books, members, loans, reservations and activity.

## Download a backup
Choose **Download** beside a saved backup to copy it somewhere safe.

## Restore a backup
Choose a ZIP produced by this application and submit it through the Restore form. Before changing data, the app checks the archive's exact file list, duplicate entries, manifest version, compressed upload size, expanded size, JSON list shapes, book/member record fields and duplicate IDs.

A safety backup of the current data is created before the restore. If writing a restored file fails, the application attempts to put the previous files back.

## Limits and recommendations
- Upload size limit: 10 MB.
- Expanded archive size limit: 20 MB.
- Backups are local files under `backups/` and excluded from Git.
- Copy important backups to a separate disk or secure cloud location. A backup on the same computer does not protect against device loss.
- This educational JSON app is not designed for concurrent multi-user writes.
