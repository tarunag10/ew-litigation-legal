# Packaging and release checks

The repository includes a portable plugin manifest and the skill under `skills/ew-litigation/`. Keep the root and skill copies aligned, and package the referenced resources together. Run `python -m unittest discover -s tests -v` to check source integrity and selected profile paths.

Before any release: verify the actual source commit, clean-tree tests on supported Python versions, manifest and all referenced files, rights and attribution, independent legal review, known limitations and a changelog. Perform an actual install and discovery smoke test separately for each claimed host, without live client data, and record the host/version and result. A source commit or CI pass is not an installed plugin or a published release. Do not publish the source as a licensed open-source package: retain the existing all-rights-reserved notice and applicable third-party rights.

If a release is found unsafe, notify the responsible maintainer through approved channels, suspend affected claims or features, preserve the old record, identify impacted users/matters under the responsible organisation's procedures, and issue a corrected version after review. Do not silently change or rewrite evidence of the prior version.
