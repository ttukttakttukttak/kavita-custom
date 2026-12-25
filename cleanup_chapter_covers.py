#!/usr/bin/env python3
"""Safely remove non-representative chapter cover references and image files from Kavita."""

import argparse
import os
import sqlite3
import sys


def get_cover_tables(cur):
    tables = []
    for (name,) in cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall():
        cols = [r[1] for r in cur.execute(f"PRAGMA table_info([{name}])").fetchall()]
        if "CoverImageFileId" in cols:
            tables.append(name)
    return tables


def get_counts(cur):
    return {
        "Series": cur.execute("SELECT COUNT(*) FROM Series").fetchone()[0],
        "Volume": cur.execute("SELECT COUNT(*) FROM Volume").fetchone()[0],
        "Chapter": cur.execute("SELECT COUNT(*) FROM Chapter").fetchone()[0],
        "AppUserProgresses": cur.execute("SELECT COUNT(*) FROM AppUserProgresses").fetchone()[0],
        "Series_with_cover": cur.execute(
            "SELECT COUNT(*) FROM Series WHERE CoverImageFileId IS NOT NULL"
        ).fetchone()[0],
        "Volume_with_cover": cur.execute(
            "SELECT COUNT(*) FROM Volume WHERE CoverImageFileId IS NOT NULL"
        ).fetchone()[0],
        "ImageFile": cur.execute("SELECT COUNT(*) FROM ImageFile").fetchone()[0],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, help="Path to kavita.db")
    parser.add_argument("--covers-dir", help="Path to Kavita config/covers directory")
    parser.add_argument(
        "--execute", action="store_true", help="Apply changes (default is dry-run)"
    )
    parser.add_argument(
        "--allow-wal", action="store_true", help="Allow non-empty -wal file"
    )
    parser.add_argument(
        "--no-vacuum", action="store_true", help="Skip VACUUM after cleanup"
    )
    parser.add_argument(
        "--db-only", action="store_true", help="Only update SQLite DB; do not delete files"
    )
    args = parser.parse_args()

    if not os.path.isfile(args.db):
        print(f"ERROR: DB file not found: {args.db}", file=sys.stderr)
        sys.exit(1)

    if not args.db_only and not args.covers_dir:
        print("ERROR: --covers-dir is required unless --db-only is set", file=sys.stderr)
        sys.exit(1)

    if not args.db_only and not os.path.isdir(args.covers_dir):
        print(f"ERROR: covers dir not found: {args.covers_dir}", file=sys.stderr)
        sys.exit(1)

    wal_path = args.db + "-wal"
    if not args.allow_wal and os.path.exists(wal_path) and os.path.getsize(wal_path) > 0:
        print(
            f"ERROR: Non-empty WAL file exists ({wal_path}, {os.path.getsize(wal_path)} bytes). "
            "Stop Kavita and checkpoint WAL first, or pass --allow-wal.",
            file=sys.stderr,
        )
        sys.exit(1)

    db_size_before = os.path.getsize(args.db)
    con = sqlite3.connect(args.db)
    cur = con.cursor()
    cur.execute("PRAGMA foreign_keys = ON;")

    cover_tables = get_cover_tables(cur)
    if "Chapter" not in cover_tables:
        print("ERROR: Chapter table missing CoverImageFileId column", file=sys.stderr)
        sys.exit(1)

    kept_union_parts = [
        f"SELECT CoverImageFileId FROM [{t}] WHERE CoverImageFileId IS NOT NULL"
        for t in cover_tables
        if t != "Chapter"
    ]
    kept_union_parts.append(
        "SELECT CoverImageFileId FROM [Chapter] WHERE CoverImageLocked = 1 AND CoverImageFileId IS NOT NULL"
    )
    kept_union_sql = " UNION ".join(kept_union_parts)

    pre = get_counts(cur)
    pre_fk_errors = set(cur.execute("PRAGMA foreign_key_check;").fetchall())
    kept_ids = {
        r[0]
        for r in cur.execute(
            f"SELECT Id FROM ImageFile WHERE Id IN ({kept_union_sql}) OR Kind != 0"
        ).fetchall()
    }
    kept_filenames = {
        r[0]
        for r in cur.execute(
            f"SELECT FileName FROM ImageFile WHERE Id IN ({kept_union_sql}) OR Kind != 0"
        ).fetchall()
        if r[0]
    }

    removable_rows = cur.execute(
        f"SELECT Id, FileName FROM ImageFile WHERE Kind = 0 AND Id NOT IN ({kept_union_sql})"
    ).fetchall()
    removable_ids = [r[0] for r in removable_rows]

    removable_chapter_count = cur.execute(
        f"""
        SELECT COUNT(*) FROM Chapter
        WHERE CoverImageFileId IS NOT NULL
          AND CoverImageLocked = 0
          AND CoverImageFileId NOT IN ({kept_union_sql})
        """
    ).fetchone()[0]

    candidate_files = []
    skipped_shared_name = 0
    for _, fn in removable_rows:
        if not fn:
            continue
        if os.path.basename(fn) != fn:
            raise ValueError(f"Unsafe FileName in ImageFile table: {fn!r}")
        if fn in kept_filenames:
            skipped_shared_name += 1
            continue
        candidate_files.append(fn)
    candidate_files = sorted(set(candidate_files))

    existing_files = []
    total_bytes = 0
    if not args.db_only:
        for fn in candidate_files:
            full_path = os.path.join(args.covers_dir, fn)
            if os.path.isfile(full_path):
                existing_files.append(full_path)
                total_bytes += os.path.getsize(full_path)

    print("=== Kavita Chapter Cover Cleanup Report ===")
    print(f"Mode:                  {'EXECUTE' if args.execute else 'DRY-RUN'}")
    print(f"DB:                    {args.db} ({db_size_before / (1024*1024):.2f} MB)")
    print(f"Cover tables scanned:  {', '.join(cover_tables)}")
    print(f"Series / Volume:       {pre['Series']} / {pre['Volume']}")
    print(f"Series / Vol w/ cover: {pre['Series_with_cover']} / {pre['Volume_with_cover']}")
    print(f"Chapters:              {pre['Chapter']}")
    print(f"AppUserProgresses:     {pre['AppUserProgresses']}")
    print(f"ImageFile total:       {pre['ImageFile']}")
    print(f"ImageFile kept:        {len(kept_ids)}")
    print(f"Chapter refs cleared:  {removable_chapter_count}")
    print(f"ImageFile removed:     {len(removable_ids)}")
    print(f"Files skipped (shared):{skipped_shared_name}")
    if not args.db_only:
        print(
            f"Disk files to delete:  {len(existing_files)} "
            f"({total_bytes / (1024*1024):.2f} MB)"
        )
    else:
        print("Disk files to delete:  (skipped, --db-only)")

    if not args.execute:
        print("\nDry-run complete. Re-run with --execute to apply changes.")
        con.close()
        return

    print("\nApplying DB cleanup transaction...")
    cur.execute("BEGIN IMMEDIATE;")
    try:
        cur.execute(
            f"""
            UPDATE Chapter
            SET CoverImageFileId = NULL,
                CoverFileWriteTimeUtc = NULL
            WHERE CoverImageFileId IS NOT NULL
              AND CoverImageLocked = 0
              AND CoverImageFileId NOT IN ({kept_union_sql})
            """
        )
        cleared_rows = cur.rowcount

        cur.execute(
            f"""
            DELETE FROM ImageFile
            WHERE Kind = 0
              AND Id NOT IN ({kept_union_sql})
            """
        )
        deleted_db_rows = cur.rowcount

        post = get_counts(cur)
        for key in (
            "Series",
            "Volume",
            "Chapter",
            "AppUserProgresses",
            "Series_with_cover",
            "Volume_with_cover",
        ):
            if post[key] != pre[key]:
                raise RuntimeError(
                    f"Safety check failed: {key} changed from {pre[key]} to {post[key]}"
                )

        fk_errors = set(cur.execute("PRAGMA foreign_key_check;").fetchall())
        new_fk_errors = fk_errors - pre_fk_errors
        if new_fk_errors:
            raise RuntimeError(
                f"Foreign key check introduced {len(new_fk_errors)} new errors: {list(new_fk_errors)[:5]}"
            )

        con.commit()
    except Exception:
        con.rollback()
        con.close()
        raise

    integrity = cur.execute("PRAGMA integrity_check;").fetchone()[0]
    if integrity != "ok":
        con.close()
        raise RuntimeError(f"SQLite integrity_check failed: {integrity}")

    print(f"DB updated: cleared {cleared_rows} Chapter refs, deleted {deleted_db_rows} ImageFile rows.")
    print(f"ImageFile remaining: {post['ImageFile']}")
    print(
        f"Checks: integrity_check={integrity}, new_foreign_key_errors=0 "
        f"(pre-existing={len(pre_fk_errors)})"
    )
    if pre_fk_errors:
        print(f"Note: pre-existing unrelated FK errors unchanged: {sorted(pre_fk_errors)[:5]}")
    print(
        f"Preserved: Series={post['Series']}, Volume={post['Volume']}, "
        f"Series_with_cover={post['Series_with_cover']}, Volume_with_cover={post['Volume_with_cover']}, "
        f"Chapter={post['Chapter']}, AppUserProgresses={post['AppUserProgresses']}"
    )

    if not args.no_vacuum:
        print("Running VACUUM...")
        cur.execute("VACUUM;")
        con.commit()

    con.close()
    db_size_after = os.path.getsize(args.db)
    print(
        f"DB size: {db_size_before / (1024*1024):.2f} MB -> "
        f"{db_size_after / (1024*1024):.2f} MB"
    )

    if not args.db_only:
        deleted_files = 0
        freed_bytes = 0
        for full_path in existing_files:
            try:
                sz = os.path.getsize(full_path)
                os.remove(full_path)
                deleted_files += 1
                freed_bytes += sz
            except FileNotFoundError:
                pass
        print(
            f"Deleted {deleted_files} cover files "
            f"({freed_bytes / (1024*1024):.2f} MB freed)."
        )


if __name__ == "__main__":
    main()
