---
name: ullrs-secret-release
description: Use when preparing, publishing, or verifying an Ullr's Secret release on GitHub, PyPI, or Read the Docs.
---

# Release Ullr's Secret

A release is complete when the GitHub Release has human-written notes, PyPI
serves the new distribution, Read the Docs has built `latest`, and `develop`
is fast-forwarded. Do not merge, tag, or publish on a prep-only request.

1. Fetch `origin` and tags. Check the working tree, open PRs, and the diff and
   history from the last released tag to `origin/develop`. Verify the intended
   changes are present. Check both Git tags and PyPI before choosing a version;
   never reuse a published version or move a release tag. Use a minor bump for
   backward-compatible features and a patch bump for fixes.
2. On current `develop`, set the same version in `setup.py`,
   `ullrs_secret/__init__.py`, and `docs/conf.py` (both `release` and
   `html_title`). Add a dated, user-facing section to `CHANGELOG.md`, reset
   `Unreleased`, and update the comparison links. Use this section verbatim as
   the GitHub Release body, not auto-generated commit notes.
3. Run `make test`, `make docs-check`, and
   `ULLRS_SECRET_NO_SHOW=1 make integration_test` for chart changes. Inspect
   relevant charts; do not commit incidental regeneration. Build the sdist
   and wheel with `python -m build --outdir <temp-dir>` and run
   `python -m twine check <temp-dir>/*` with build and Twine installed. Use
   system temporary directories for scratch notes, logs, and build outputs.
4. Commit and push the release prep on `develop`. Open a `develop` → `main`
   release PR. Check the diff and checks, then merge with a **merge commit**
   (`gh pr merge --merge`), not squash or rebase. Do not delete `develop`.
5. Fetch `origin/main`. Verify the PR's merge SHA is on `main` and carries
   the intended version. Create the annotated `vX.Y.Z` tag at that SHA and
   push only the tag. The tag triggers `.github/workflows/release.yml`;
   do not upload manually. Wait for the **Publish to PyPI** run to succeed.
6. Publish the visible GitHub Release using the existing tag and the changelog
   section: `gh release create vX.Y.Z --verify-tag --title "vX.Y.Z" --notes-file <notes>`.
   Verify the release URL and body, the PyPI sdist and wheel, and that a fresh
   environment can install `ullrs-secret==X.Y.Z` and run `ullrs-secret --help`.
   Check the Read the Docs `latest` build for the merge SHA; it tracks `main`.
7. Fast-forward `develop` to the released `origin/main` commit and push.
   If the branches diverged, stop and report rather than forcing the update.
   Report the version, release URLs, and any gate that is still pending.

If publishing fails after the tag is pushed, inspect the failed run and
report the exact state. Do not retag, overwrite packages, or call it released
just because the GitHub tag exists.
