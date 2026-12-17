# Latest-version coverage on the CNCF SBOM corpus

A study for BOMHort's dependency intelligence work on [version distance](https://github.com/seebom-labs/BOMHort/issues/509) and [end-of-life detection](https://github.com/seebom-labs/BOMHort/issues/510). It measures version coverage and lookup cost on the CNCF SBOM corpus that BOMHort's example ingests.

[Version and request-cost report](data/analysis.txt) · [Lifecycle report](data/eol-analysis.txt)

The study extends the [container-image coverage check](https://github.com/seebom-labs/BOMHort/issues/509#issuecomment-7465029412) and the [source-SBOM survey](https://github.com/seebom-labs/BOMHort/issues/509#issuecomment-7482589065) by measuring alternate Go major paths and the request savings from the proposed batch-first lookup.

## How the study produces its reports

```mermaid
flowchart TD
    subgraph corpus["1. Prepare the inputs"]
        direction LR
        sboms["220 project SBOMs<br/>Parse package URLs and versions"] ~~~ images["16 container image SBOMs<br/>Read distro qualifiers"]
    end

    subgraph lookups["2. Measure two kinds of coverage"]
        direction LR
        versions["Versions<br/>deps.dev batch, Go proxy<br/>and alternate major paths"] ~~~ lifecycle["Lifecycle<br/>endoflife.date identifiers,<br/>release cycles and distro map"]
    end

    subgraph reports["3. Rebuild offline"]
        direction LR
        versionreport["analysis.txt<br/>Version coverage and request cost"] ~~~ eolreport["eol-analysis.txt<br/>Lifecycle coverage and unmatched entries"]
    end

    corpus --> lookups
    lookups --> reports
```

The version report calculates lookup costs from the saved responses. The lifecycle report evaluates the captured product data. Both can be rebuilt offline with `make analyze`.

### Two cases that change the design

| Case | Evidence | What the interface should show |
|---|---|---|
| Go major on another module path | One external-secrets SBOM entry uses `evanphx/json-patch@v0.5.2`. The original path still resolves to `v0.5.2`, while `/v5` has a newer major. | Show the same-path result and a separate newer-major-path finding. It may require a migration. |
| A disputed lifecycle classification | The saved snapshot flags 118 of 184 projects with package URLs. Excluding only Gorilla's disputed entry leaves 11 flagged projects. | Keep the source and date visible so operators can inspect the classification behind the fleet total. |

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

A Go v2 or later can use a different module path (`.../v2`, or `gopkg.in/x.v3`), so a same-path lookup can miss the newer major. For every Go module I checked whether a clean release `vN.x.y` (no pre-release, no pseudo-version) exists under the next five major paths, using deps.dev `GetPackage`, and read the latest version on the module's own path from `proxy.golang.org/<module>/@latest`.

| | |
|---:|---|
| 356 of 3,742 (9.5%) | distinct Go modules with a newer major under another path |
| 163 of 170 (95.9%) | SBOMs with Go modules that contain at least one of them |
| 794 of 28,664 (2.8%) | Go entries with a clean version that are a major behind on the same path |
| 2,785 of 28,664 (9.7%) | the same entries, a major behind on the same path or through a newer path |

4,344 Go entries are pseudo-versions or unparsable and count as unknown, not as current.

For example, `github.com/evanphx/json-patch` has v0.5.2 on its original path while `/v5` exists. Thirty-seven modules reached the five-major probe limit. An alternate path signals version availability. Maintainers still need to check compatibility and project lineage.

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

Among packages resolved by the batch lookup, the estimate includes a separate `GetPackage` call if any resolved installed version is non-default. That gives **6,403 versus 8,929 calls**, about 28% fewer. Entries without a usable version fall outside the estimate and may need a separate lookup.

The batch itself takes 181 POSTs because deps.dev returns 100 results per page. At two requests per second, the batch pages take about 1.5 minutes and the package lookups about 53 minutes, before Go path probes.

## 4. End of life (#510)

On 17 December I matched the same corpus to endoflife.date (490 products) through the 985 package URL identifiers it publishes. A version with no listed cycle is reported as not evaluated with a reason, never as supported.

| | |
|---:|---|
| 282 of 50,110 (0.6%) | entries that match a product, 21 products in all |
| 212 / 27 / 43 | end of life / supported / not evaluated (30 without a usable version, 13 with no matching cycle) |
| 118 of 184 | projects with package URLs that have at least one end-of-life entry |
| 11 of 184 | the same without the Gorilla Go libraries |

The disputed [Gorilla classification](https://github.com/endoflife-date/endoflife.date/pull/10239) accounts for 107 projects flagged in this snapshot. Matching by product name also creates false positives, for example mapping `github.com/json-iterator/go` to Go. Keep exact package URLs and source provenance so an operator can check the underlying lifecycle record.

The 16-image Syft sample tests distro matching. Of the eight images on supported distros, four included a package whose upstream version was past end of life. Debian 12's Perl package illustrates why upstream and distro support should be shown separately.

## Limits

- One day's data. deps.dev and the proxy change daily.
- The newest SBOM per project only. 36 SBOMs carry no package URLs.
- Go paths are case-sensitive on deps.dev. The probe used paths as written in the SBOMs.
- The exploratory Go collector caches failed requests after retrying, and its CSV uses `status: ok` even when a lookup was unavailable. The retained local cache for this snapshot had a response for each of the 21,788 distinct request URLs: 4,223 HTTP 200 responses and 17,565 HTTP 404 responses. Future runs can misclassify temporary failures as missing data. A production resolver should keep unavailable lookups distinct from definitive negatives and retry temporary failures.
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
