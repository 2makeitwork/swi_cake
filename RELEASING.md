# Publishing swi_iceberg to PyPI

## Check a build

In [GitHub Actions](https://github.com/2makeitwork/swi_cake/actions/workflows/publish.yml),
choose **Run workflow** on `main`. A manual run builds the source archive
and wheel, checks the package metadata, and installs the wheel with its
test dependencies. It runs the tests and draws both plant examples using
the files from the unpacked source archive. Download the two files from
the **distributions** artifact. A manual run always skips the upload to PyPI.

## Configure the publisher once

For the first release, use [PyPI's pending publisher form](https://pypi.org/manage/account/publishing/).
Select GitHub and enter the following values.

| Field | Value |
| --- | --- |
| PyPI project name | `swi_iceberg` |
| Owner | `2makeitwork` |
| Repository name | `swi_cake` |
| Workflow name | `publish.yml` |
| Environment name | `pypi` |

The [GitHub environment](https://github.com/2makeitwork/swi_cake/settings/environments)
allows only tags matching `pypi-v*`. Only the publishing job can request
an identity token. PyPI verifies that identity and issues short-lived upload
credentials. The first successful upload creates the PyPI project and converts
the pending publisher into a project publisher.

## Publish a version

1. Check the version in `pyproject.toml` and `src/swi_iceberg/__init__.py`.
   Run the manual check on the commit you intend to release.
2. Create a [GitHub release](https://github.com/2makeitwork/swi_cake/releases/new)
   at that commit with the package version prefixed by `pypi-v`. For example,
   use `pypi-v1.4.0` for version `1.4.0`.
3. Publish the release with the prerelease option cleared. The workflow checks
   the exact tag against `pyproject.toml`, rebuilds and tests the distributions,
   and uploads those files to PyPI. A tag push alone, a prerelease, or a release
   of the visual specification under a tag such as `v1.3.3` will not upload a package.
4. Verify the files on the [PyPI project page](https://pypi.org/project/swi-iceberg/)
   and install the released version in a clean Python environment.

```sh
python -m pip install "swi_iceberg[plot]==1.4.0"
python -c "import swi_iceberg; print(swi_iceberg.__version__)"
```

For later releases, substitute the new package version in the command.

## Maintain the GitHub Pages site

GitHub Pages serves [`docs/`](docs/) from `main`. The
[`.nojekyll`](docs/.nojekyll) file disables Jekyll. Edit [`README.md`](README.md)
and regenerate [`docs/index.html`](docs/index.html) with the local build script
`node private/verify/scripts/build-landing.mjs`. The script lives outside
the tracked files. A rebuild overwrites direct edits to the HTML.

[`docs/CNAME`](docs/CNAME) specifies `swi-iceberg.swi-energy.com`. Its DNS
record in Cloudflare points to `2makeitwork.github.io`. Keep the separate records
for `swi-energy.com` and `www.swi-energy.com` on the company site. Leave the
GitHub Pages record unproxied until GitHub issues the certificate for this
hostname. When using the Cloudflare proxy, select **Full (strict)** for
SSL/TLS and enable **Always Use HTTPS**.
