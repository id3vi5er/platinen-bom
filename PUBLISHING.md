# Publishing a version

1. Set the version in `platinen_bom/__init__.py` and `pcm/metadata.json`.
2. Run `python -m unittest discover tests`, then `python tools/build_package.py`.
3. Commit, including `repository/`. Do not push yet.
4. Create the release first, so the download exists before anyone is pointed to it:
   `git tag v1.0.0`, `git push origin v1.0.0`, then
   `gh release create v1.0.0 dist/platinen-bom-1.0.0-pcm.zip --title "Platinen-BOM 1.0.0"`
5. Push `main`. From now on KiCad offers the version to everyone who added our repository.

A released zip must never change, because its checksum is stored in KiCad's index. For a fix, raise the version.

## Official KiCad repository

Our own repository works at once. Being in KiCad's default list needs a merge request on GitLab:

1. Fork <https://gitlab.com/kicad/addons/metadata> and create a branch.
2. Copy `dist/official/packages/com.github.id3vi5er.platinen-bom/` into its `packages/` folder.
3. Push. The pipeline of the fork checks the package and builds a test repository; try that one in KiCad.
4. Open the merge request and wait for the KiCad team. After the merge it can take a day to appear.

Updates work the same way. The rules are at <https://dev-docs.kicad.org/en/addons/>. The ones that matter here:

- The GitHub repository has to be public, with a way to report issues, and under a license compatible with the GPL.
- The identifier cannot be changed after the merge.
- The version entry of a published release must stay as it is.

## KiCad 11

The toolbar button uses KiCad's old Python interface (`pcbnew`, "SWIG"). It is deprecated and expected to go away with KiCad 11, which is why `kicad_version_max` is 10. Only `platinen_bom/plugin.py` depends on it. Everything else reads the board file directly and will keep working; the button then needs a small successor based on the new IPC interface.
