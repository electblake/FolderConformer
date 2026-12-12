---
name: release-this
description: Publish a FolderConformer Windows release to GitHub with gh CLI.
---

# Release This

1. From the repository root, bump `project.version` in [pyproject.toml](../../../pyproject.toml), run `uv lock --offline`, and add a dated entry to [CHANGELOG.md](../../../CHANGELOG.md).
2. Follow [Build This](../build-this/SKILL.md) to test only the changes, run [build.py](../../../packaging/build.py), and generate the SHA-256 file. Never run Setup.
3. Save the new changelog section without its version heading to `build/<version>-release-notes.md`.
4. Commit only the release changes. Run each command in PowerShell, stopping on failure.

   ```powershell
   $version = uv version --short
   $exe = "dist/installer/FolderConformer-$version-windows-amd64-Setup.exe"
   $commit = git rev-parse HEAD
   git push origin HEAD:refs/heads/main
   gh release create "v$version" $exe "$exe.sha256" --repo electblake/FolderConformer --target $commit --title "FolderConformer $version" --notes-file "build/$version-release-notes.md" --latest
   gh release view "v$version" --repo electblake/FolderConformer --json url,tagName,targetCommitish,isDraft,isPrerelease,assets
   ```

5. Verify the tag, commit, published status, installer, and checksum. Return the release URL.
