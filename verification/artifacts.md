# Stored evidence and public GDS downloads

The current r17 six-stream attestation uses Git files. No production object or release is
needed for that revision. A **new** generated file larger than 5,000,000 bytes as produced goes
to the artifact store. Keep history intact. Do not use Git LFS, compression or splitting to fit
the Git limit. Under [decision 0015](../spec/decisions/0015-routed-lvs-report-storage.md),
an unpinned LVS failure can still have a disclosed derived summary. A cited report must
always be the full native report, including its mismatch list.

## Verify an existing revision

Run from the checkout root on Linux. Install both [pinned packages](../README.md#t1-evidence)
for `klt` and the `python3` used by nested commands. Use a clean checkout. The required
`signoff` job uses the same commands, plus the existing record gates and inventory replays.

```sh
python3 -I verification/check_artifacts.py audit --base "$base"
python3 -I verification/check_artifacts.py release
python3 -I verification/check_artifacts.py check
```

- Set `base` to the change's base commit. The audit checks the Git index, including every
  revision under `evidence/artifacts/rN/`. Each change may append at most one revision,
  with a number higher than all existing revisions. Include both `manifest.json` and its
  own `summary.json`. Release and broker checks run on the highest numeric revision,
  which is the entire active set. Repeat any still-needed entries when appending a revision.
  A stored blob anywhere in the index fails, including a renamed copy. The one exception
  is the summary at the exact path declared in its manifest.
- `release` checks the public links and the uncompressed downloads independently.
- `check` performs a **fresh** `klt artifact verify MANIFEST --format json`, requires
  `ok` for every exact entry, then uses `klt artifact get MANIFEST --all` into empty
  scratch space. It stages verified files at their original names and stored GDS also
  at their literal `artifact:<key>` paths for native item 2 replay. An existing different
  file fails. Keep these copies untracked. The `fetch` action runs just this retrieval
  phase. Never substitute a saved verification result, `--local`, a public download or a
  locally generated layout for the live broker check.
- The broker URL is supplied by `KLT_ARTIFACT_BROKER`. Before adopting a stored revision,
  configure the Actions variable of that name and, if necessary, `SIGNOFF_RUNNER` for
  a broker-connected hosted worker. The default is `ubuntu-latest`. Use an isolated,
  disposable worker with read-only access limited to this public evidence. Never give
  pull request code access to a privileged runner or a write-capable broker. A missing
  broker fails stored signoff. Tracked signoff needs no broker.
- The grader resolves stored layout members via `--artifact-manifest` on the grading
  command only. At klt 0.10.12, physical reports still name the original paths. Their
  `input_verified` can be null for untracked layouts. The gate pairs each cited layout
  path and digest with its attested stream, checks ERC and reassembles the column.
  Both digital items 4 and 11 require routed slice LVS. Item 11 also requires column ERC
  and slice P&R. On the analog side, item 4 covers all four cells and item 11 pairs
  each cell's ERC with its LVS.
  Run the inventory commands from [signoff.yml](../.github/workflows/signoff.yml)
  in the same checkout. In particular item 8 replays DRC, the pad record, item 2 and
  routed LVS. A matching verdict alone cannot pass a failed replay.

**Offline comparison** uses no broker. Run `python3 -I layout/pnr/regen.py --check`
with the pinned PDK and routing tools, then `python3 -I layout/assemble_column.py --check`.
The first command discards its scratch output. For a stored slice, supply a previously
fetched or freshly generated `layout/slice_routed.gds` before assembly. Before import,
`--check` compares a stored slice to the active digest and a tracked slice byte for byte
to the Git index. Both generators compare stored output to the active
manifest by SHA-256 and tracked output byte for byte. DEF, SPEF, Verilog and SDF retain
their existing comparisons, including SDF date normalization.

## Record and publish a new revision

1. In a clean producer checkout, record the design commit and generate the native outputs.
   When producing a new slice, run these commands before staging the new manifest.

   ```sh
   python3 -I layout/pnr/regen.py
   python3 -I layout/assemble_column.py --new-slice
   ```

   `--new-slice` explicitly uses the newly written `layout/slice_routed.gds` even when
   the active manifest still selects the previous slice. It cannot be combined with
   `--check`. For a column-only change, use plain assembly with the selected slice.
   Use a new revision directory, for example `rev=evidence/artifacts/r1` and
   `mkdir "$rev"` after creating the parent directory. Set `manifest=$rev/manifest.json`.
   On an authorized producer with store access, run the applicable commands below.
   Always pass the original repository-relative filenames. Use a new report revision
   for a new run. Leave old evidence and past commits untouched.

   ```sh
   klt artifact put layout/slice_routed.gds layout/lane_column.gds \
       --media-type application/octet-stream --manifest "$manifest"
   # When a full report also goes to the store
   klt artifact put "$report" --media-type application/json --manifest "$manifest"
   ```

2. **Publish every stored layout in the change that first ships it.** Create a public
   GitHub release for the design revision with each GDS as an asset, optionally gzipped.
   State each uncompressed SHA-256 in the release notes and on the same line as its
   direct Markdown link in the root README. For example, with an unused tag and both layouts stored,

   ```sh
   sha256sum layout/slice_routed.gds layout/lane_column.gds
   gh release create "$tag" --target "$(git rev-parse HEAD)" --notes-file "$notes" \
       layout/slice_routed.gds layout/lane_column.gds
   ```

   Use `https://github.com/2AMLogic/asap7-ucie-phy/releases/download/TAG/FILENAME.gds`
   (or `.gds.gz`). Any preview that previously read a tree path must download that asset,
   decompress if needed and verify the uncompressed SHA-256 against the manifest before
   rendering. Do not render a leftover tree copy. This publication is independent of
   Bronze packaging and gallery ingestion.

3. Write `$rev/summary.json` with the following fields. The design revision must agree
   with the producer commit. See the [fixture](test_artifacts.py) for a complete example.

   | Field | Value |
   | --- | --- |
   | `design_revision` | Full Git commit of the design used to produce the files |
   | `klt`, `klayout` | Version strings from the two `.github/*-version` pins |
   | `lambdapdk_sha256` | Archive SHA-256 from `design/lambdapdk.py` |
   | `command`, `checks` | Generation commands and check results as strings, including any failures |
   | `release_assets` | Map from original layout names to direct asset URLs, empty for reports only |

   ```sh
   klt artifact put "$rev/summary.json" --media-type application/json --manifest "$manifest"
   klt artifact verify "$manifest" --format json
   git add "$rev"
   python3 -I verification/check_artifacts.py release
   python3 -I verification/check_artifacts.py fetch
   python3 -I verification/check_artifacts.py item2-argv
   ```

   Remove superseded layout paths from the index when adopting their new stored outputs.
   Keep the four cell streams and any non-stored layout tracked. Never stage downloaded
   objects. Review `git diff --cached` before committing.

4. Use the printed argument array to mint a new `evidence/item2.rN.json` with `-o`.
   Keep the corresponding `attest/item2.rN.json` inventory's six original paths, refresh
   its hashes, envelope file and command. Pin both item 2 citations to the same envelope
   and its `provenance.input.content_hash`. Update physical reports and their citations
   using original paths, including for stored full reports. Update item 8's citations,
   report links and check commands, including the printed item 2 command followed by
   `--check` and the new envelope path. Re-attest and refresh affected pins. Re-attest
   item 10 in the same commit as README or workflow changes.
5. Generate the verdict using `klt signoff --manifest manifests/asap7-ucie-phy.json
   --artifact-manifest "$manifest" --format json`. Inspect every status and reason before
   recording it. Run the checks above and replay all inventories.

## Exercise without production objects

```sh
python3 -I verification/check_item8_evidence.py fetch-pdk "$scratch"
export LAMBDAPDK_ARCHIVE="$scratch/lambdapdk.tar.gz"
python3 -I verification/test_artifacts.py
```

Set `scratch` to the absolute path of an empty directory and use a full Git checkout. The fixture takes the
tracked control at `3e59f617` and tests slice-only, column-only and both stored, including
the full routed LVS report. It uses real klt commands with a loopback broker and in-memory
release downloads. It creates no public release and makes no production custody claim.
