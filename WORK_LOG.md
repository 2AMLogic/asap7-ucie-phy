# Work Log

Chronological record of merged PRs and closed issues. Maintained by the Guide
triage role; entries are newest first.

## Entries

## Archives

- [2026-10](work_log/WORK_LOG_2026-10.md)

### 2026-12-25

- **PR #460**: sta: declare rx_clk to place-and-route in scratch and measure the slice again (#456)
- **Issue #456** (closed): Declare the forwarded clock in place-and-route and measure the slice again at the target rate
- **PR #458**: drc: measure klt route_pin_access controls on the routed slice (#455)
- **Issue #455** (closed): Measure klt's new route_pin_access controls on the routed slice's 406 M1/V1 violations, in scratch

### 2026-12-24

- **PR #453**: chore(loom): resync installed Loom to v0.20.176

### 2026-12-22

- **PR #449**: chore(loom): resync installed Loom to v0.20.165
- **PR #447**: chore(loom): resync installed Loom to v0.20.164
- **PR #446**: feat: trace paired V1 landings to pin access and grade tech-LEF levers
- **Issue #444** (closed): Investigate a legal route for V1 landings facing standard-cell M1
- **PR #443**: feat: measure the klt 0.10.9 landing repair on the routed slice
- **Issue #435** (closed): Measure the released V1 landing repair on the routed slice

### 2026-12-21

- **PR #440**: feat: add target-clock post-route STA record for both clock domains
- **PR #434**: docs: refresh the roadmap to 2026-12-21
- **Issue #436** (closed): Measure routed timing at the 4 GHz target across both clock domains
- **PR #439**: docs: correct README account of routed STA and SDF loopback
- **Issue #437** (closed): Correct the README account of routed STA and SDF loopback coverage

### 2026-12-17

- **PR #432**: Bump Repo Skills 0.26.1 -> 0.29.20

### 2026-12-16

- **PR #431**: chore(loom): resync installed Loom to v0.20.144
- **PR #423**: chore(loom): resync installed Loom to v0.20.136

### 2026-12-15

- **PR #429**: fix(verification): carry mixed SDF COND arcs into timing wrappers
- **PR #427**: docs: restate the r13 DRC pin-bump ownership as completed work
- **PR #425**: fix(verification): carry twinless SDF COND arcs into timing wrappers for Icarus
- **Issue #424** (closed): verification/drc/README.md still names closed #274 as the owner of the klt pin bump
- **PR #418**: docs: track item 7 digital work and update upstream SDF status

### 2026-12-13

- **PR #422**: feat: route column supply grid, add cell taps, and close T1 item 11
- **PR #421**: feat: close digital LVS match via 38-cell exclusion and P&R staging
- **PR #420**: docs: attribute routed-slice LVS r21 residue to dropped port aliases
- **PR #414**: chore(loom): resync installed Loom to v0.20.125
- **Issue #27** (closed): T1 item 11 (power delivery): klt erc supply spec for the lane column plus PDN and power-connectivity evidence
- **Issue #20** (closed): T1 item 4 (LVS clean): klt lvs match for the drawn TX/RX cells and the routed datapath against item-1 netlists
- **PR #416**: test: record the 1 ns routed SDF annotation refusal
- **PR #415**: fix: enclose drawn V1 cuts in M1 and re-route slice on klt 0.10.0
- **Issue #274** (closed): T1 item 7 (digital): re-take the SDF-annotated run on the current routed slice, then bump the klt pin to the first release carrying klayout-tools#6075
- **Issue #394** (closed): layout: on klt >= 0.10.0, enclose every drawn V1 in M1 (gen_cells_gds.py) and re-route the slice through the r8 chain - the two in-repo halves left before the item-3 clean run (#19)

### 2026-12-12

- **PR #402**: ci: retire the WORK_PLAN _Generated: stamp guard
- **Issue #401** (closed): Retire the WORK_PLAN _Generated: stamp guard (3 files, 565 lines): the installed Guide writes and strips the stamp itself

### 2026-12-10

- **PR #413**: feat(rtl): record r11 accept fan-out split as measured, not adopted
- **Issue #403** (closed): Record gate fails on any deletion-only commit range: --diff-filter=ACMR excludes D, so the empty-range guard fires
- **Issue #72** (closed): T1 item 5 (corner verification, digital): close CDC FIFO setup timing per the decision 0007 ruling and re-run klt sta at tt/ss/ff

### 2026-12-08

- **PR #412**: chore: bump klt pin to 0.10.0, migrate the signoff manifest and record the time-unit SDF refusal
- **PR #410**: chore(loom): resync installed Loom to v0.20.112
- **PR #405**: feat(rtl): add rx_cdc_empty_flag behind FLAGMOD, record r10 STA

### 2026-12-07

- **PR #409**: chore(loom): resync installed Loom to v0.20.108
- **PR #407**: chore(loom): resync installed Loom to v0.20.103
- **PR #406**: fix: stop the record gate failing on deletion-only commit ranges

### 2026-12-06

- **PR #395**: chore(loom): resync installed Loom to v0.20.95
- **PR #396**: docs: record DRC r13 on the released klt 0.10.0 deck (not clean)

### 2026-12-05

- **PR #391**: chore(loom): resync installed Loom to v0.20.92

### 2026-12-04

- **PR #389**: chore(loom): resync installed Loom to v0.20.87
- **PR #388**: refactor: bind all four OSDI netlists to the klt adapter
- **Issue #289** (closed): Remove Cell.render_osdi() in design/gen_cells.py: unify all four design/sim/*.osdi.sp files on design/sim/regen.py
- **PR #385**: chore(loom): resync installed Loom to v0.20.86
- **PR #381**: chore(loom): resync installed Loom to v0.20.84

### 2026-12-03

- **PR #375**: test: read the stamp-aware renderer from the installed Guide
- **Issue #374** (closed): Exercise the installed stamp-aware Guide renderer in the work-plan self-test
- **Issue #369** (closed): slice_routed.r13.refnets.py finish() produces non-deterministic of_which_port_bits on assign-aliased nets
- **PR #370**: fix: classify assign equivalence classes by port root in refnets
- **Issue #366** (closed): Reuse r13 netdiff Verilog and SPICE parsers in slice_routed.r13.refnets.py
- **PR #367**: refactor: reuse r13 netdiff parsers in refnets via a pin-occurrence counter
- **Issue #362** (closed): netdiff: non-matched net-correspondence buckets are unreachable after a successful anchor_pair, so the r18 bijection self-check clause cannot fail
- **PR #365**: fix: make the r18 netdiff bijection self-check an uncounted guard
- **Issue #359** (closed): Reuse synthesis and STA PDK staging in the constraint sweep
- **PR #364**: refactor: share PDK staging recipes between regen scripts and sweep
- **Issue #361** (closed): Reuse r13 pairing setup and net-correspondence helpers in slice_routed.r18.netdiff.py
- **PR #363**: refactor: share r13 netdiff pairing setup and net correspondence with the r18 sibling

### 2026-12-02

- **PR #358**: test: replace exec shims with function doubles in stream selftest
- **Issue #356** (closed): Remove the executable scratch-file requirement from the JSON stream-walker self-test
- **PR #353**: test: replace exec shims with function doubles in work-plan selftest
- **Issue #352** (closed): Remove executable shims from the work-plan guard self-test

### 2026-12-01

- **PR #340**: chore(loom): resync installed Loom to v0.20.59

### 2026-11-30

- **Issue #335** (closed): gitignore: drop the now-redundant local .loom/account-ranking.codex line (issue #283's instruction has come due)
- **PR #341**: chore(gitignore): drop repo-local .loom/account-ranking.codex duplicate
- **Issue #337** (closed): Make the WORK_PLAN timestamp guard follow the installed Guide renderer
- **PR #338**: fix(verification): make the WORK_PLAN stamp guard follow the installed Guide
- **PR #334**: chore: resync installed Loom surfaces

### 2026-11-24

- **PR #330**: ci: discover T1 attestation checks from the block manifest
- **Issue #325** (closed): Consolidate the four hardcoded klt signoff --attest steps in .github/workflows/signoff.yml into one manifest-driven loop
- **PR #327**: test(verification): commit the stream-splitter regression selftest
- **Issue #324** (closed): Commit a regression test for the JSON stream splitter's byte-exact slices (CI never exercises the split leg)
- **PR #309**: fix(verification): unify JSON stream walker and preserve split bytes
- **Issue #308** (closed): Share the JSON stream parser so split records preserve CRLF bytes
- **PR #322**: docs: index decision records 0006-0015 in spec/README and re-attest envelope
- **PR #321**: verification: gate that every decision record is in the item-10 inventory
- **Issue #319** (closed): Nothing fails when a new spec/decisions/ record is left out of the item-10 hygiene inventory
- **Issue #318** (closed): spec/README.md decision index stops at 0005; records 0006-0015 are missing

### 2026-11-23

- **PR #317**: chore: register decision record 0015 in the T1 item-10 inventory
- **PR #307**: feat(sim): measure proposed clock rows a7-a10 at the 0013 PVT tuples; record the tx_cell PEX probe and file the ratification handoff
- **PR #305**: docs(spec): record the future-only storage rule for failing routed-slice LVS reports
- **PR #304**: analog: upsize the tx_cell stage-1 select path to close row a3 at SS
- **Issue #316** (closed): Stale prose in design/gen_cells.py docstring and sim/README.md pex-sanitisation parenthetical after the #297 TX resize
- **Issue #315** (closed): Register decision record 0015 as a T1 item-10 hygiene member
- **Issue #297** (closed): TX mux-to-pad delay misses the 16 GT/s target at SS: a3 select-path delay 34.7 ps vs 31.25 ps (fallback clears)
- **Issue #279** (closed): Measure forwarded-clock rows, probe TX extraction and assemble the ratification handoff
- **Issue #276** (closed): spec: propose analog spec rows for the drawn TX/RX cells (decision record, status proposed) with provisional TT/SS/FF measurements (T1 items 5, 6, 7 analog)
- **Issue #136** (closed): Document how to store future failing routed-slice LVS reports
- **PR #313**: fix: register decision records 0011 and 0013 in the T1 item-10 hygiene inventory
- **PR #310**: synth: exclude klt's 17 KNOWN_UNSUPPORTED_ASAP7_CELLS masters and clear the AOI21x1 LVS fold at the source
- **PR #303**: docs(erc): disclose declared label layers with no text per stream
- **PR #302**: docs(sim): describe envelope report paths as repo-relative members
- **PR #299**: refactor: source the tool-pin guard from one shared verification helper
- **PR #298**: feat(sim): measure proposed data-cell rows a1-a5 at the 0013 PVT tuples; record a6 as refused at the pin
- **PR #296**: verification: exercise the r18 census production helpers in the selftest
- **PR #285**: verification: add klt erc supply spec and reports for the drawn cells and lane column
- **PR #281**: docs(spec): propose cell-level analog spec rows for the drawn cells (decision 0013)
- **Issue #311** (closed): T1 item-10 hygiene inventory omits decision records 0011 and 0013
- **Issue #301** (closed): ERC record: disclose the declared label layers that carry no text in each stream
- **Issue #300** (closed): sim/README.md still describes the rows batch-set envelope report paths as client-local scratch
- **Issue #295** (closed): Unify the tool-pin check helpers duplicated across three verification scripts
- **Issue #294** (closed): Replace self-testing law_of() and constant-sum theater in slice_routed.r18.netdiff.selftest.py with real production-helper tests
- **Issue #290** (closed): layout: decide on the r11 gate-eligible place-and-route settings (utilization 45, core margin 0.95): adopt through the r8 chain or decline
- **Issue #287** (closed): LVS (digital) residual: the pinned library's AOI21x1 series-stack fold carries all 186 unmerged-finger errors and the +372-device surplus
- **Issue #278** (closed): Measure the proposed TX and RX data-cell rows and probe statistical yield at the pin
- **Issue #277** (closed): Draft the four-cell analog row definitions and verify the effect on digital item 6
- **Issue #275** (closed): T1 item 11: commit the klt erc supply spec and report for the drawn cells and the lane column now (the ERC half of #27 does not wait on LVS)

### 2026-11-22

- **PR #293**: verification: unify the duplicated deck-exception post-filters, drop the dead --list mode
- **PR #291**: drc: record r11 - in-flow P&R lever sweep and the M1.S.* / M5.W.3 attributions (via landing pad, deck W.3 edge pairing)
- **PR #288**: Attribute the routed-slice LVS residue: r18 census, tap-gap attribution (klayout-tools#7182), failing r19 of record
- **Issue #292** (closed): Simplify verification/check-records-json.sh: unify duplicated deck-exception filters and drop dead --list mode
- **Issue #273** (closed): LVS (digital): attribute the r17 routed-slice residue after the grid restore and tie the supply/well domain stream-side (child of #20)
- **Issue #272** (closed): layout: clear the four remaining DRC families on the lane column (successor to #228, for #19): r10 is 15,600 violations / 8 rules

### 2026-11-21

- **PR #284**: chore: ignore .loom/account-ranking.codex daemon runtime state
- **Issue #283** (closed): gitignore: .loom/account-ranking.codex is untracked daemon runtime state (loom-managed block, fix is upstream)

### 2026-11-20

- **PR #280**: docs: re-measure the klt 0.9.2 SDF-annotated refusal on the current routed slice
- **PR #269**: docs(spec): append r9 supersession of the #178 tail section's r7 clause; re-attest T1 item-10 envelope
- **Issue #202** (closed): spec: the #178 tail section still names attest/item1.r7.json as the item-1 inventory of record

### 2026-11-18

- **PR #265**: drc: re-take lane-column DRC on the klayout pin as r10, superseding off-pin r9
- **Issue #257** (closed): drc: r9 lane-column envelope was taken off the committed klayout pin (0.30.13 vs 0.30.12)
- **PR #263**: ci: guard WORK_PLAN plan-body region against _Generated: lines
- **PR #260**: docs: correct the SDF refusal diagnostic count to the recorded 4
- **Issue #264** (closed): work-plan-region guard will false-positive if Loom resyncs to a stamp-on-write guide.md (#13909)
- **Issue #262** (closed): Guide's hand-applied WORK_PLAN refresh keeps re-adding the _Generated: line inside guide:plan-body
- **Issue #258** (closed): docs: characterization report cites the SDF refusal as 8 diagnostics; the record says 4
- **PR #256**: synth: move abc driving_cell off excluded BUFx2 to BUFx3 and re-take netlist-bound records
- **Issue #253** (closed): synth: adopt non-excluded abc_constr.driving_cell and re-take netlist-bound records
- **PR #254**: synth: record dont_use timing-loss variant sweep; driving_cell BUFx3 recovers r5
- **Issue #236** (closed): synth: dont_use excludes rather than substitutes — measure whether a legal cell set clears SDT.ACTIVE.AUX.2 without the pre-route timing cost
- **PR #251**: fix(pnr): bound the SDF selftest's whole-file failure message
- **Issue #250** (closed): layout: pnr selftest expect() dumps the whole 2.5 MB SDF on a committed-file failure
- **PR #249**: test: pin regen.py's SDF DATE normalization with a stdlib self-test
- **Issue #247** (closed): layout: regen.py's sdf_without_date normalization has no committed selftest
- **PR #246**: layout: gate the post-route netlist and SDF in regen.py --check
- **Issue #235** (closed): layout: slice_routed.v and slice_routed.sdf have no drift gate and are not hash-bound by any envelope
- **PR #243**: manifests: bind resolve-record-base.sh into the T1 item-10 hygiene inventory
- **Issue #241** (closed): Consider binding verification/resolve-record-base.sh into the T1 item-10 inventory
- **PR #240**: ci: fail-closed merge_group base for the record gate
- **Issue #238** (closed): Merge queue: add the merge_group trigger and adapt the PR-metadata gates
- **PR #234**: layout: clear SDT.ACTIVE.AUX.2 at the source by excluding the ten deviating masters (r8)
- **Issue #228** (closed): layout: clear the remaining DRC violations on the assembled lane column (successor to #64, for #19)

### 2026-11-17

- **PR #231**: docs: record r7 - via_pad_trim cannot touch the lane column M1.S.* family
- **PR #230**: docs: trace the lane-column grid families to the shipped PDN recipe (r6)
- **PR #224**: feat: restore a deck-clean-path M5/M6 power grid on the routed slice (recipe straps, power complete)
- **Issue #66** (closed): Layout: restore a deck-clean M5/M6 power grid on the routed slice (PDN is partial after #64)
- **PR #225**: chore(loom): resync installed Loom to v0.19.1306
- **PR #199**: fix: true provenance header on design/sim/*.osdi.sp plus drift check
- **Issue #192** (closed): Fix false 'generated by gen_cells.py' header on design/sim/*.osdi.sp and guard against drift

### 2026-11-16

- **PR #185**: config: wire buildGate to ./check.sh so pre-PR receipts are earned, not skipped
- **Issue #158** (closed): Wire buildGate.command at ./check.sh so the pre-flight receipt is earned, not skipped
- **PR #207**: chore(loom): resync installed Loom to v0.19.1302
- **PR #218**: fix: gate changed records through the single record-set rule; cite decision 0012 in signoff.yml
- **Issue #217** (closed): Record gate tidy-ups: signoff.yml cites the wrong decision number, and the record-set rule has two copies
- **PR #216**: docs: cite only item 10 from the T1 item-10 envelope in README
- **Issue #209** (closed): README § "T1 evidence" attributes items 1, 2 and 9 to the item-10 envelope, which cites only item 10
- **PR #206**: signoff: gate records added or changed by a commit range on absolute host paths (forward-only)
- **Issue #172** (closed): 54 absolute host paths in 22 committed evidence records, including four that leak a home-directory path
- **PR #214**: signoff: wire netdiff-pairing-self-test into the item-10 checks array
- **Issue #198** (closed): Nothing re-runs the netdiff pairing self-test: wire slice_routed.r13.netdiff.selftest.py into the item-10 inventory checks
- **PR #212**: drc: record lane-column re-run at pinned klt 0.9.2 on committed streams; no delta vs r3
- **PR #205**: records: validate .json evidence records per document as JSON streams (0011)
- **Issue #191** (closed): evidence/item4-lvs/slice_routed.r13.refnets.json is a two-document JSON stream, so no JSON-validity gate can cover it
- **Issue #64** (closed): Layout: clear remaining router-metal and cell DRC violations on the assembled lane column
- **PR #208**: docs: drop hand-copied per-item T1 status from README, keep aggregates and tool pointer
- **Issue #171** (closed): Decide whether § "T1 evidence" should keep hand-copied per-item status at all
- **PR #201**: signoff: bind design/sim/regen.py in the item-1 inventory of record (r9)
- **PR #189**: docs: split T1 item 10 remediation into member-edit and inventory-edit cases
- **Issue #182** (closed): Item-1 attestation binds no hash for design/sim/regen.py, the script backing its newest freshness check
- **Issue #184** (closed): Item 10: stale inventory description, and no remediation path for an 'inventory itself changed' drift

### 2026-11-15

- **PR #196**: signoff: attest T1 item 8 (characterization report) with per-corner metric bindings and a sta check-input mode
- **PR #195**: docs: record measured klt 0.9.2 SDF drop counts and fix contradictory COND wording in verification README
- **PR #194**: gate: one klt lint-envelope JSON-validity gate over the whole tracked record set
- **PR #179**: feat(signoff): bind tx_cell.osdi.sp to a re-adapt check, attest item 1 as r8
- **Issue #193** (closed): Record the klt 0.9.2 SDF drop counts in-repo, and fix the contradictory COND wording in verification/README.md
- **Issue #166** (closed): Replace the three directory-scoped JSON-validity gates with `klt env-provenance lint-envelope` over the whole tracked record set
- **Issue #163** (closed): Bind design/sim/tx_cell.osdi.sp to a re-adapt check: nothing re-runs the klt adaptation that produces it, and its in-file provenance names the wrong generator
- **Issue #24** (closed): T1 item 8 (characterization report): aggregated per-row report with Fmax, area and power across TT/SS/FF
- **PR #197**: fix: defer contested pairing claims and assert instance-map injectivity in the r13 netdiff
- **PR #190**: Pin klt 0.9.2 and record the SDF-annotated run's bit-select residual refusal
- **PR #186**: evidence: per-net diff attributes the r5-r13 LVS residue to the layout supply/well domain; routed circuits correspond exactly
- **Issue #187** (closed): netdiff pairing: instance injectivity is unasserted (a double-pairing would still report 100% coverage)
- **Issue #169** (closed): Determine the r5–r13 net.split/net.merged LVS residue: per-net diff of the r13 extract against layout/slice_routed.v
- **Issue #23** (closed): T1 item 7 (post-layout verification): SDF-annotated functional re-run of the cocotb suite on the routed slice netlist
- **PR #183**: Correct the item-1 r2-r7 chain note: six byte-identical files, r2 included
- **PR #181**: fix(signoff): item 9 drift message now separates testbench from inventory edits
- **PR #177**: signoff: gate the five unwired layout guards in the T1 item 10 inventory
- **PR #176**: sim: logic-level ASAP7 BSIM-CMG runs of rx_cell, tx_clk_cell and rx_clk_cell (decision 0010 route)
- **PR #173**: fix: ignore root pnpm install artifacts (node_modules/, /pnpm-lock.yaml)
- **Issue #178** (closed): spec/asap7-bringup.md item-1 convention section: 'byte-identical except for the r2 sources edit' reads as if r2 differs from r3-r7
- **Issue #175** (closed): Run the unwired layout self-tests and drift checks in the T1 item 10 inventory
- **Issue #159** (closed): signoff.yml: item 9 drift message tells you to edit the block manifest, which pins the inventory not the envelope
- **Issue #157** (closed): gitignore node_modules/ and pnpm-lock.yaml: pnpm run leaves them untracked at the repo root
- **Issue #150** (closed): Logic-level ASAP7 BSIM-CMG simulation of rx_cell, tx_clk_cell and rx_clk_cell (decision 0010 method)
- **PR #174**: fix: re-pin klt 0.9.1 in the item 9 inventory and regenerate its chain
- **PR #170**: evidence: rule out the reference netlist in digital LVS and determine the residue (r13)
- **PR #168**: docs: record the reuse-the-inventory convention for item-1 re-attestations
- **PR #164**: build: give klayout one pin file and make the item-10 re-attest reproduce CI
- **PR #161**: test: reject a scenario phase that is a whole multiple of the replay grid
- **PR #156**: feat: replace package.json's exit-0 stub gates with a real stdlib-only check script
- **Issue #160** (closed): manifests/attest/item9.json pins klt 0.8.0 but .github/klt-version is 0.9.1
- **Issue #154** (closed): The documented item-10 re-attest command leaves klayout unpinned; CI pins it to 0.30.12
- **Issue #153** (closed): Stop package.json's four exit-0 stub gates from reporting a vacuous pass
- **Issue #152** (closed): verification: guard against a vacuous forwarded-clock phase check (phase % quantum == 0)
- **Issue #145** (closed): Stop copying an unchanged item-1 inventory per re-attestation: attest/item1.r2-r7 are six byte-identical files

### 2026-11-14

- **PR #167**: docs: align README status, maturity ladder and T1 figures with the verdict
- **PR #165**: fix: stage DEF PINS geometry on the metal drawing layer so top-level pins extract
- **PR #155**: evidence: record a klt 0.9.1 DRC run on the committed slice and lane column
- **PR #147**: docs: roadmap as of 2026-11-13
- **Issue #151** (closed): README status and T1 section contradict the committed verdict (drawn cells, column, analog LVS, STA r5, decision 0010)
- **Issue #149** (closed): Diagnose why the routed slice extracts 2 top-level pins against 266 in the LVS reference
- **Issue #148** (closed): Record a klt drc run on the current committed lane column (no run exists since the re-route)
- **PR #146**: fix: name README and signoff.yml as T1 item-10 inventory members, and make the signoff failure say how to fix itself
- **PR #144**: fix(verification): apply the forwarded-clock phase offset the slice bench documents
- **PR #143**: attest: bind decision records 0006-0010 to T1 item 10
- **Issue #142** (closed): Testbench claims a forwarded-clock phase offset it never applies: verification/test_slice.py threads phase_ps through three layers and never reads it
- **Issue #141** (closed): T1 item-10 hygiene inventory omits ratified decisions 0006-0010
- **Issue #140** (closed): Docs PRs that edit README.md must carry the re-attested T1 item-10 envelope

### 2026-11-13

- **PR #129**: feat(sim): ASAP7 BSIM-CMG logic-level deck for tx_cell, batch-run at TT/SS/FF
- **Issue #128** (closed): Analog T1: add an ASAP7 ngspice deck and run it on the batch layer (fleet ngspice 47 is ready)

### 2026-11-12

- **PR #126**: Bump Repo Skills 0.25.10 -> 0.26.1

### 2026-11-11

- **PR #123**: feat(layout): emit post-route netlist and SDF, add SDF-annotated verification harness

### 2026-11-07

- **PR #121**: Bump Repo Skills 0.25.1 -> 0.25.10
- **PR #118**: fix(layout): regenerate lane column for re-routed slice, attest item2 r7
- **Issue #114** (closed): Layout: regenerate lane_column.gds after the routed slice re-route

### 2026-11-06

- **PR #116**: docs(evidence): record routed-datapath LVS on the re-routed stream, still mismatch (r10, r11)
- **PR #115**: layout: re-route slice_routed.gds from the re-synthesized netlist
- **PR #113**: feat(layout): add PDK-free regen.py --check-input drift check
- **PR #110**: docs(spec): trace routed-datapath LVS mismatch to a stale routed stream
- **Issue #112** (closed): Add a toolless freshness check binding slice_routed.gds to the netlist it was routed from
- **Issue #109** (closed): Layout: re-route layout/slice_routed.gds from the current synthesized netlist
- **PR #108**: docs(evidence): record AND2x2 single-cell LVS probe, library cell matches in isolation
- **PR #107**: docs(evidence): record routed-datapath LVS with top-level pin anchoring off (r8), still mismatch
- **PR #106**: docs(spec): analyse r7 routed-datapath LVS mismatch categories
- **PR #105**: docs(evidence): record klt 0.9.1 routed-datapath LVS (r7), still mismatch after the #4954 fix

### 2026-11-05

- **PR #102**: docs(evidence): record flattened routed-datapath LVS (r6) and zero-device cause
- **PR #101**: fix(evidence): pin item-4 LVS citations to the layout input hash and bump klt to 0.9.0
- **PR #100**: docs(evidence): record routed-datapath LVS compare mismatch under klt 0.9.0 (r5)

### 2026-11-04

- **PR #98**: feat(rtl): register empty and next Gray pointer in rx_cdc_fifo, record r5/r6 STA

### 2026-11-02

- **PR #96**: docs(evidence): record routed-datapath LVS refusal on pin-name case (r4)
- **PR #95**: docs(evidence): record routed-datapath LVS refusal on escaped module name
- **PR #94**: fix(layout): write the routed slice GDS at dbu 0.00025 um via output_dbu_um
- **Issue #93** (closed): Layout: write the routed slice GDS at dbu 0.00025 um so klt lvs accepts it
- **PR #92**: docs(evidence): fresh drawn-cell LVS matches and refused routed-datapath LVS record

### 2026-11-01

- **PR #90**: fix: derive lambdapdk version in sta/regen.py from the single pin
- **Issue #88** (closed): Derive lambdapdk version in sta/regen.py from the single pin (L.VERSION)

- **PR #86**: feat(rtl): registered one-hot read-select in rx_cdc_fifo, record r4 STA
- **PR #81**: feat(synth): re-synthesize slice with abc -constr and record r3 STA

### 2026-10-31

- **PR #83**: Bump Repo Skills 0.24.7 -> 0.25.1

### 2026-10-29

- **PR #78**: fix(rtl): ungate CDC FIFO rdata load; re-synthesized STA still fails setup

### 2026-10-28

- **PR #73**: fix(signoff): clear item-10 stale_evidence and align README T1 section
- **Issue #70** (closed): T1 item 10 (repo hygiene): re-pin the stale item-10 manifest hash and make the README T1 section match the verdict
- **PR #74**: docs(spec): declare item 6 analog partition a gap, scope not_applicable to digital
- **Issue #71** (closed): T1 item 6 (Monte Carlo, analog partition): resolve not_applicable_wrong_partition for the drawn TX/RX cells
- **PR #68**: docs(drc): attribute the last unexplained router M4 residual to a filed tool gap
- **PR #67**: fix(layout): put router metal on the deck grid and redraw TX/RX cells to the deck; lane-column DRC 408,004 -> 8,208
- **PR #62**: fix(layout): stage the ASAP7 layer map for the slice P&R merge; attribute lane-column DRC violations
- **Issue #57** (closed): Layout: lane column fails ASAP7 DRC (8.1M violations, 65 rules); unblock T1 item 3
- **PR #60**: refactor: share merged_liberty and derive PnR archive root from the lambdapdk pin
- **Issue #54** (closed): Finish lambdapdk consolidation: dedupe merged_liberty and the hardcoded pin path in PnR regen
- **PR #61**: feat(layout): draw wells, contacts, vias and routing in the TX/RX cells; klt lvs matches
- **Issue #55** (closed): Draw wells, contacts and routing in the TX/RX cell generator so klt lvs can extract the committed topology
- **PR #56**: feat(layout): write drawn streams at dbu 0.00025 um for klt's asap7 deck
- **Issue #52** (closed): Regenerate drawn cells and lane column at dbu 0.00025 um so klt accepts them for the asap7 deck
- **PR #58**: docs(verification): record failing klt drc run on the lane column
- **PR #53**: docs(evidence): record klt lvs refusals for both partitions; shipped-cell compare matches
- **PR #50**: feat(layout): assemble the 17-lane bump-pitch column and attest T1 item 2
- **Issue #35** (closed): T1 item 2c: lane-column assembly, pad check record and item-2 envelope
- **Issue #18** (closed): T1 item 2 (layout): routed lane-datapath GDS from a committed P&R flow plus drawn TX/RX cell GDS placed in the bump-pitch lane column

### 2026-10-27

- **PR #48**: fix: load pinned lambdapdk module directly in PnR regen script
- **Issue #47** (closed): Remove duplicate Liberty merge in layout/pnr/regen.py; it still calls names db763e1 moved
- **PR #46**: chore: ignore negative-control functional-verification reports
- **Issue #38** (closed): Gitignore verification/*.negative-control.report.json written by functional_verification.sh
- **PR #44**: refactor: share lambdapdk pin, fetch and Liberty merge between synth and STA regen
- **Issue #40** (closed): Consolidate duplicated lambdapdk fetch and Liberty merge in the two regen scripts
- **PR #43**: feat: add committed place-and-route flow and routed GDS for the synthesized slice
- **Issue #33** (closed): T1 item 2a: P&R flow and routed GDS of the slice datapath
- **PR #42**: docs: analyse pre-route setup failure and propose CDC FIFO read-enable decision
- **Issue #39** (closed): Diagnose pre-route setup violations in the CDC FIFO (negative slack at tt/ss/ff) and propose a closure path
- **PR #41**: docs(manifest): record analog half of item 5 as a declared gap
- **PR #37**: feat(evidence): record pre-route STA and functional-verification reports for item 5 digital
- **Issue #21** (closed): T1 item 5 (corner verification): klt sta at RVT TT/SS/FF plus a klt functional-verification report for the lane datapath
- **PR #36**: feat: add generator and GDS for drawn TX/RX cell footprints
- **Issue #34** (closed): T1 item 2b: drawn TX/RX cell GDS generator within the lane-cell budget
- **PR #31**: docs: add item-10 hygiene inventory, attestation envelope and README reproduce section
- **Issue #26** (closed): T1 item 10 (repo hygiene): hygiene inventory and klt signoff --attest 10 envelope
- **PR #30**: feat(signoff): attest T1 item 9 testbenches and gate drift in CI
- **Issue #25** (closed): T1 item 9 (testbenches shipped): testbench inventory and klt signoff --attest 9 envelope
- **PR #29**: feat(design): attest T1 item 1 with synthesized slice netlist and drawn-cell SPICE
- **Issue #17** (closed): T1 item 1 (design sources): synthesized ASAP7 gate-level netlist for rtl/slice.v plus TX-driver/RX-front-end schematic netlists
- **PR #28**: docs(spec): record that no ratified spec row is statistical (T1 item 6)
- **Issue #22** (closed): T1 item 6 (Monte Carlo): record that no ratified spec row is statistical

