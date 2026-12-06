#!/usr/bin/env python3
"""
Cryptographic File Originality & Integrity Verifier
for E8-Lattice-Singularity-The-Geometric-Architecture-of-our-Universe.

Zero external dependencies (Python 3 standard library only).

Usage:
  python3 verify_original.py                       # Verify all canonical files in this repo
  python3 verify_original.py path/to/file.md       # Check if any file is an exact original
  python3 verify_original.py --json path/to/file   # Machine-readable JSON output
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

MANIFEST_NAME = "integrity_manifest.json"
CANONICAL_FILES = [
    (
        "E8Lattice_SIngularity_Neon_Corrected_v2.md",
        "Unified Single-Book Manuscript (Golden Pi Edition)",
    ),
    (
        "E83Dargongenerated.html",
        "Interactive 3D E8 x 64-Tetrahedron WebGL Visualization",
    ),
    (
        "index.html",
        "GitHub Pages Entrypoint (Exact Copy of E83Dargongenerated.html)",
    ),
    (
        "verify_original.py",
        "CLI File Originality Verifier",
    ),
    (
        "README.md",
        "Repository Overview & Verification Guide",
    ),
]


def compute_digests(path: Path) -> dict[str, Any]:
    """Compute exact byte length, SHA-256, and SHA-512 digests in streaming chunks."""
    h256 = hashlib.sha256()
    h512 = hashlib.sha512()
    size = 0
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(131072), b""):
            size += len(chunk)
            h256.update(chunk)
            h512.update(chunk)
    return {
        "bytes": size,
        "sha256": h256.hexdigest(),
        "sha512": h512.hexdigest(),
    }


def generate_manifest(repo_dir: Path) -> dict[str, Any]:
    """Regenerate integrity_manifest.json and SHA256SUMS.txt from canonical repo files."""
    files_meta: list[dict[str, Any]] = []
    sha256_lines: list[str] = []

    for rel_name, description in CANONICAL_FILES:
        fpath = repo_dir / rel_name
        if not fpath.is_file():
            raise FileNotFoundError(f"Canonical file missing: {fpath}")
        digests = compute_digests(fpath)
        files_meta.append(
            {
                "filename": rel_name,
                "description": description,
                "bytes": digests["bytes"],
                "sha256": digests["sha256"],
                "sha512": digests["sha512"],
            }
        )
        sha256_lines.append(f"{digests['sha256']}  {rel_name}")

    manifest = {
        "schema_version": "1.0.0",
        "repository": "e8latticesingularity/E8-Lattice-Singularity-The-Geometric-Architecture-of-our-Universe",
        "author": "Dr. Csonka György Zbigniew",
        "zenodo_record": "https://zenodo.org/records/24789023",
        "verification_repo": "https://github.com/e8latticesingularity/E8-IVM-7.5-Verification",
        "files": files_meta,
    }
    (repo_dir / MANIFEST_NAME).write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (repo_dir / "SHA256SUMS.txt").write_text("\n".join(sha256_lines) + "\n", encoding="utf-8")
    return manifest


def load_manifest(manifest_path: Path) -> dict[str, Any]:
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def check_file(target: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    """Check whether a local file matches an official original in the manifest."""
    if not target.is_file():
        return {
            "path": str(target),
            "filename": target.name,
            "status": "MISSING",
            "is_original": False,
            "message": "File does not exist on disk.",
        }

    computed = compute_digests(target)
    entries = manifest["files"]

    # Find all manifest entries whose SHA-256 and SHA-512 match identically
    hash_matches = [
        e
        for e in entries
        if e["sha256"] == computed["sha256"]
        and e["sha512"] == computed["sha512"]
        and e["bytes"] == computed["bytes"]
    ]
    name_matches = [e for e in entries if e["filename"] == target.name]

    if hash_matches:
        exact_name = [e for e in hash_matches if e["filename"] == target.name]
        if exact_name:
            matched = exact_name[0]
            return {
                "path": str(target),
                "filename": target.name,
                "status": "ORIGINAL",
                "is_original": True,
                "matched_canonical": matched["filename"],
                "description": matched["description"],
                "bytes": computed["bytes"],
                "sha256": computed["sha256"],
                "sha512": computed["sha512"],
                "message": f"Exact byte-for-byte original of {matched['filename']}.",
            }
        canonical_names = [e["filename"] for e in hash_matches]
        return {
            "path": str(target),
            "filename": target.name,
            "status": "ORIGINAL_RENAMED",
            "is_original": True,
            "matched_canonical": canonical_names[0],
            "all_matching_canonicals": canonical_names,
            "description": hash_matches[0]["description"],
            "bytes": computed["bytes"],
            "sha256": computed["sha256"],
            "sha512": computed["sha512"],
            "message": (
                f"Content is 100% original (byte-for-byte identical to "
                f"{', '.join(canonical_names)}), saved under filename '{target.name}'."
            ),
        }

    if name_matches:
        expected = name_matches[0]
        byte_diff = computed["bytes"] - expected["bytes"]
        return {
            "path": str(target),
            "filename": target.name,
            "status": "MODIFIED",
            "is_original": False,
            "expected_canonical": expected["filename"],
            "bytes": computed["bytes"],
            "expected_bytes": expected["bytes"],
            "byte_delta": byte_diff,
            "sha256": computed["sha256"],
            "expected_sha256": expected["sha256"],
            "sha512": computed["sha512"],
            "message": (
                f"NOT ORIGINAL: '{target.name}' does not match official SHA-256 "
                f"(size delta: {byte_diff:+d} bytes)."
            ),
        }

    return {
        "path": str(target),
        "filename": target.name,
        "status": "UNKNOWN_OR_MODIFIED",
        "is_original": False,
        "bytes": computed["bytes"],
        "sha256": computed["sha256"],
        "sha512": computed["sha512"],
        "message": "No matching official hash found in integrity_manifest.json.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify whether local files are exact originals from the E8 Lattice Singularity repository."
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="File path(s) to check. Omit to verify all canonical files in the repository.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path(__file__).resolve().parent / MANIFEST_NAME,
        help="Path to integrity_manifest.json.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON.",
    )
    parser.add_argument(
        "--generate-manifest",
        action="store_true",
        help="Regenerate integrity_manifest.json and SHA256SUMS.txt in the repository root.",
    )
    args = parser.parse_args()

    repo_dir = Path(__file__).resolve().parent
    if args.generate_manifest:
        manifest = generate_manifest(repo_dir)
        if args.json:
            print(json.dumps(manifest, indent=2, ensure_ascii=False))
        else:
            print(f"Generated {MANIFEST_NAME} and SHA256SUMS.txt ({len(manifest['files'])} files).")
        return 0

    manifest = load_manifest(args.manifest)
    targets = (
        [Path(f) for f in args.files]
        if args.files
        else [repo_dir / entry["filename"] for entry in manifest["files"]]
    )

    results = [check_file(t, manifest) for t in targets]
    all_ok = all(r["is_original"] for r in results)

    if args.json:
        print(
            json.dumps(
                {
                    "all_original": all_ok,
                    "manifest": str(args.manifest),
                    "results": results,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0 if all_ok else 1

    print("=" * 76)
    print(" E8 LATTICE SINGULARITY — FILE ORIGINALITY VERIFIER (SHA-256 / SHA-512)")
    print("=" * 76)
    for r in results:
        tag = {
            "ORIGINAL": "ORIGINAL",
            "ORIGINAL_RENAMED": "ORIGINAL (RENAMED)",
            "MODIFIED": "MODIFIED / TAMPERED",
            "UNKNOWN_OR_MODIFIED": "NOT ORIGINAL",
            "MISSING": "MISSING",
        }.get(r["status"], r["status"])
        print(f" [{tag}] {r['filename']}")
        print(f"   Detail  : {r['message']}")
        if "bytes" in r:
            print(f"   Bytes   : {r['bytes']:,}")
        if "sha256" in r:
            print(f"   SHA-256 : {r['sha256']}")
        if "expected_sha256" in r:
            print(f"   Expected: {r['expected_sha256']}")
    print("-" * 76)
    print(f" Verdict : {'ALL FILES VERIFIED ORIGINAL' if all_ok else 'VERIFICATION FAILED'}")
    print("=" * 76)
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
