# Latest-version coverage on the CNCF SBOM corpus

A measurement for two open design questions in [BOMHort](https://github.com/seebom-labs/BOMHort) issue #509 (outdated components and version distance): how far a deps.dev based "latest version" check gets on real SBOMs, where a simple comparison gives the wrong answer for Go, and what a refresh costs in requests.

Data collected on 16 December 2026. The corpus is the newest release SBOM of each project in the public `cncf-project-sboms` bucket, the bucket BOMHort's CNCF example ingests.

## What was already known, and what this adds

In #509, antcybersec measured source coverage on 15 container images (2,413 purls). Ujjwaljain16 measured 20 source SBOMs, found Go only 3% a major behind, called that a blind spot because a Go v2 is a different module path, and counted 13% of Go versions as pseudo-versions. Dasmat13 proposed calling `GetPackage` only when versionbatch says a version is not the default, or when the version is empty.

This study uses the whole bucket and measures those three points: how big the Go blind spot is, what the pseudo-versions are, and how many requests the `isDefault` shortcut saves.

## Corpus

| | |
|---|---:|
| SBOMs (newest release per project) | 220 |
| generator `bom` / `mikebom` | 147 / 73 |
| SBOMs without any package URL | 36 |
| package URL entries | 50,110 |
| Go / npm / Cargo / Maven / PyPI / generic | 33,008 / 11,775 / 3,935 / 709 / 633 / 50 |
| entries without a version | 1,031 (2.1%) |

Selection takes keys of the form `project/version/file` and the highest version per project. 15 keys of sub-module SBOMs (for example `kpt/porch/v0.0.30/...`) are left out. For kpt the only top-level key has no version folder, and it is used.

## 1. Go: newer majors under a different module path

A Go v2 or later is a different module (`.../v2`, or `gopkg.in/x.v3`), so the latest version of the module named in the SBOM never shows it. For every Go module I checked whether a clean release `vN.x.y` (no pre-release, no pseudo-version) exists under the next five major paths, using deps.dev `GetPackage`, and read the latest version on the module's own path from `proxy.golang.org/<module>/@latest`.

| | |
|---:|---|
| 356 of 3,742 (9.5%) | distinct Go modules with a newer major under another path |
| 163 of 170 (95.9%) | SBOMs with Go modules that contain at least one of them |
| 794 of 28,664 (2.8%) | Go entries with a clean version that are a major behind on the same path |
| 2,785 of 28,664 (9.7%) | the same entries, a major behind on the same path or through a newer path |

4,344 Go entries are pseudo-versions or unparsable and count as unknown, not as current.

Most common, by number of SBOMs: `go.yaml.in/yaml/v3` and `/v2` (v4.0.0 exists, 106 and 103), `gopkg.in/evanphx/json-patch.v4` (100), `gopkg.in/yaml.v2` (98), `sigs.k8s.io/structured-merge-diff/v6` (83), `gomodules.xyz/jsonpatch/v2` (82), `github.com/evanphx/json-patch` (latest on its own path is v0.5.2, while `/v5` exists, 70), `github.com/cenkalti/backoff/v4` (v7 exists, 66).

Majors get skipped, as json-patch shows, so probing only `N+1` is not enough. 37 modules reach the probe limit of five majors ahead, mostly Azure SDK modules and wasmtime-go.

For #509: on the same path alone, a check finds about two in seven of the Go entries that are really a major behind. Probing `/v(N+1)` to `/v(N+k)` on deps.dev, cached per module path and recorded as its own source, closes most of the gap.

## 2. Go pseudo-versions

| | |
|---:|---|
| 4,343 of 33,008 (13.2%) | Go entries on a pseudo-version |
| 3,260 of 4,343 (75.1%) | of those, on modules whose `@latest` is itself a pseudo-version, so no tagged release on that path (`k8s.io/utils`, `k8s.io/kube-openapi`, `sigs.k8s.io/json`) |
| 604 of 1,060 (57.0%) | where a tagged release exists, the pseudo-version commit is newer than it |
| 317 of 1,060 (29.9%) | where a tagged release exists, the commit is more than a year older |

For most pseudo-versions there is no release to measure against, and when there is one the commit is often ahead of it. That supports storing `unknown`, as #509 proposes. The commit date could be shown as a separate age for the minority that is clearly behind.

## 3. Requests for the versionbatch-first idea

Over the 18,033 distinct versions in deps.dev ecosystems:

| Ecosystem | Versions | Found | Already default | Packages that still need GetPackage |
|---|---:|---:|---:|---:|
| Go | 8,777 | 96.5% | 18.4% | 2,469 of 3,578 |
| npm | 6,083 | 99.3% | 21.4% | 2,427 of 3,374 |
| Cargo | 2,069 | 97.1% | 20.7% | 905 of 1,246 |
| Maven | 641 | 76.6% | 9.2% | 325 of 367 |
| PyPI | 463 | 96.1% | 20.9% | 277 of 364 |

- About one version in five is already the default, so the shortcut cuts `GetPackage` calls from 8,929 to 6,403, about 28%. Entries without a version (1,031) need `GetPackage` either way.
- deps.dev returns versionbatch results 100 per page (1,000 requested came back as 10 pages of 100). BOMHort's `fetchLicenseBatch` re-sends the whole request, up to 5,000 keys or about 478 KB, with every page token. The 18,033 versions take 181 POSTs.
- At BOMHort's deps.dev limit of 2 requests a second, that is about 1.5 minutes of batch pages and about 53 minutes of `GetPackage`, before the Go path probes. Caching `GetPackage` per package with a TTL is where most of the saving is.

## 4. End of life (#510)

On 17 December I matched the same corpus to endoflife.date (490 products) through the 985 package URL identifiers it publishes. A version with no listed cycle is reported as not evaluated with a reason, never as supported.

| | |
|---:|---|
| 282 of 50,110 (0.6%) | entries that match a product, 21 products in all |
| 212 / 27 / 43 | end of life / supported / not evaluated (30 without a usable version, 13 with no matching cycle) |
| 118 of 184 | projects with package URLs that have at least one end-of-life entry |
| 11 of 184 | the same without the Gorilla Go libraries |

One source entry decides the fleet number. endoflife.date marked the Gorilla toolkit as discontinued in November 2025 because of low activity since its revival ([#8896](https://github.com/endoflife-date/endoflife.date/pull/8896)). The eight Gorilla repositories I checked are not archived, and [#10239](https://github.com/endoflife-date/endoflife.date/issues/10239) asks to reverse it. 107 projects would be flagged for Gorilla alone.

The 13 entries with no matching cycle are `github.com/prometheus/prometheus`: the Go module is at v0.308 while the product cycles are 3.x.

Matching by product name instead of package URL would add 715 entries from 134 packages, for example `github.com/json-iterator/go` read as Go (141) and `github.com/lann/ps` read as PowerShell (21).

These source SBOMs hold no distro packages, so I also scanned 16 official container images with Syft 1.57.2, hand-picked to mix supported and end-of-life releases across deb, apk and rpm. A map of nine distro names gave every image's distro a status from the `?distro=` qualifier. All 16 were evaluated, 8 supported and 8 end of life. `python:3.8-slim` is past end of life on a supported Debian 12, so both layers have to be shown. On the 8 images with a supported distro, 4 contain a distro package whose upstream version is past end of life (Perl 5.36 on Debian 12, Python 3.9 on Amazon Linux 2023), although the distro supports it.

For #510: keep the source with each fact, let operators override an entry, match by package URL only, and judge distro packages by the distro's date.

## Limits

- One day's data. deps.dev and the proxy change daily.
- The newest SBOM per project only. 36 SBOMs carry no package URLs.
- "Newer major exists" means deps.dev lists a clean `vN.x.y` under that path. It does not mean the upgrade is easy or the old major unmaintained. A fork or renamed module could create a path I count.
- Go paths are case-sensitive on deps.dev. I used them as written in the SBOMs.
- 7 of the 1,060 tagged latest versions in section 2 are pre-releases.
- Request counts ignore response times and quotas.
- Section 4 uses one endoflife.date snapshot. The images are a small hand-picked sample that tests the matching, not a picture of a real fleet.

## Reproduce

```sh
make test       # unit tests (pytest), offline
make analyze    # rebuilds data/analysis.txt and data/eol-analysis.txt from the committed files, offline
make fetch      # downloads the SBOMs again (about 775 MB, not committed)
make study      # repeats the deps.dev and Go proxy lookups, cached under data/
```

Python 3.10 or later. The scripts use the standard library only, the tests use pytest. `data/analysis.txt` and `data/eol-analysis.txt` hold the computed numbers above.
