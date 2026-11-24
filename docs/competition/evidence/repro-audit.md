# Reproducibility audit

Recomputed by `forgebench bench repro` from fresh clones of the pinned commits (definitions in `forgebench.benchmark.repro`). ✔ = recomputed value equals the recorded one, ✘ = differs, – = not applicable or no data.

| task | commit-pinned | lockfiles | recipe-pinned | image-tag | image-present | package-integrity | reference-reapplies | outcomes-consistent | harbor-provenance | harbor-reruns |
|---|---|---|---|---|---|---|---|---|---|---|
| `fastapi-template__F-2deaf64935__child-collection` | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| `fastapi-template__F-3baa275665__list-filter` | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| `fastapi-template__F-4d9c143867__uniqueness-rule` | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| `fastapi-template__F-c0225de352__csv-export` | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| `fastapi-template__F-f6518a8c7d__list-filter` | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| `petclinic__F-3cdb1d3fb7__crud-gap` | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| `petclinic__F-919c01ccc4__csv-export` | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| `petclinic__F-d148210fc1__uniqueness-rule` | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| `flashnotes__F-0c48c077fe__crud-gap` | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |

## Details

### `fastapi-template__F-2deaf64935__child-collection`

- ✔ **commit-pinned**: fresh clone 77e550a73bb4 tree d307eca14f23 vs recorded d307eca14f23
- ✔ **lockfiles**: 3 lockfiles identical
- ✔ **recipe-pinned**: 2 base images, all by digest
- ✔ **image-tag**: recomputed forgebench-env-fastapi-template:7ce4412897de vs recorded forgebench-env-fastapi-template:7ce4412897de; recipe text identical
- ✔ **image-present**: local sha256:1da27a714386 vs recorded sha256:1da27a714386
- ✔ **package-integrity**: schema, checksums and files OK
- ✔ **reference-reapplies**: both patches apply to the fresh clone; test files byte-identical
- ✔ **outcomes-consistent**: reference run + 2 reruns; flaky []
- ✔ **harbor-provenance**: commit and patch checksums match; 31 files, 0 changed
- ✔ **harbor-reruns**: oracle rewards [1.0, 1.0, 1.0], nop rewards [0.0, 0.0]

### `fastapi-template__F-3baa275665__list-filter`

- ✔ **commit-pinned**: fresh clone 77e550a73bb4 tree d307eca14f23 vs recorded d307eca14f23
- ✔ **lockfiles**: 3 lockfiles identical
- ✔ **recipe-pinned**: 2 base images, all by digest
- ✔ **image-tag**: recomputed forgebench-env-fastapi-template:7ce4412897de vs recorded forgebench-env-fastapi-template:7ce4412897de; recipe text identical
- ✔ **image-present**: local sha256:1da27a714386 vs recorded sha256:1da27a714386
- ✔ **package-integrity**: schema, checksums and files OK
- ✔ **reference-reapplies**: both patches apply to the fresh clone; test files byte-identical
- ✔ **outcomes-consistent**: reference run + 2 reruns; flaky []
- ✔ **harbor-provenance**: commit and patch checksums match; 31 files, 0 changed
- ✔ **harbor-reruns**: oracle rewards [1.0, 1.0, 1.0], nop rewards [0.0, 0.0]

### `fastapi-template__F-4d9c143867__uniqueness-rule`

- ✔ **commit-pinned**: fresh clone 77e550a73bb4 tree d307eca14f23 vs recorded d307eca14f23
- ✔ **lockfiles**: 3 lockfiles identical
- ✔ **recipe-pinned**: 2 base images, all by digest
- ✔ **image-tag**: recomputed forgebench-env-fastapi-template:7ce4412897de vs recorded forgebench-env-fastapi-template:7ce4412897de; recipe text identical
- ✔ **image-present**: local sha256:1da27a714386 vs recorded sha256:1da27a714386
- ✔ **package-integrity**: schema, checksums and files OK
- ✔ **reference-reapplies**: both patches apply to the fresh clone; test files byte-identical
- ✔ **outcomes-consistent**: reference run + 2 reruns; flaky []
- ✔ **harbor-provenance**: commit and patch checksums match; 31 files, 0 changed
- ✔ **harbor-reruns**: oracle rewards [1.0, 1.0, 1.0], nop rewards [0.0, 0.0]

### `fastapi-template__F-c0225de352__csv-export`

- ✔ **commit-pinned**: fresh clone 77e550a73bb4 tree d307eca14f23 vs recorded d307eca14f23
- ✔ **lockfiles**: 3 lockfiles identical
- ✔ **recipe-pinned**: 2 base images, all by digest
- ✔ **image-tag**: recomputed forgebench-env-fastapi-template:7ce4412897de vs recorded forgebench-env-fastapi-template:7ce4412897de; recipe text identical
- ✔ **image-present**: local sha256:1da27a714386 vs recorded sha256:1da27a714386
- ✔ **package-integrity**: schema, checksums and files OK
- ✔ **reference-reapplies**: both patches apply to the fresh clone; test files byte-identical
- ✔ **outcomes-consistent**: reference run + 2 reruns; flaky []
- ✔ **harbor-provenance**: commit and patch checksums match; 31 files, 0 changed
- ✔ **harbor-reruns**: oracle rewards [1.0, 1.0, 1.0], nop rewards [0.0, 0.0]

### `fastapi-template__F-f6518a8c7d__list-filter`

- ✔ **commit-pinned**: fresh clone 77e550a73bb4 tree d307eca14f23 vs recorded d307eca14f23
- ✔ **lockfiles**: 3 lockfiles identical
- ✔ **recipe-pinned**: 2 base images, all by digest
- ✔ **image-tag**: recomputed forgebench-env-fastapi-template:7ce4412897de vs recorded forgebench-env-fastapi-template:7ce4412897de; recipe text identical
- ✔ **image-present**: local sha256:1da27a714386 vs recorded sha256:1da27a714386
- ✔ **package-integrity**: schema, checksums and files OK
- ✔ **reference-reapplies**: both patches apply to the fresh clone; test files byte-identical
- ✔ **outcomes-consistent**: reference run + 2 reruns; flaky []
- ✔ **harbor-provenance**: commit and patch checksums match; 31 files, 0 changed
- ✔ **harbor-reruns**: oracle rewards [1.0, 1.0, 1.0], nop rewards [0.0, 0.0]

### `petclinic__F-3cdb1d3fb7__crud-gap`

- ✔ **commit-pinned**: fresh clone 500158f73241 tree 37586ef83808 vs recorded 37586ef83808
- ✔ **lockfiles**: 2 lockfiles identical
- ✔ **recipe-pinned**: 1 base images, all by digest
- ✔ **image-tag**: recomputed forgebench-env-petclinic:81806fefceba vs recorded forgebench-env-petclinic:81806fefceba; recipe text identical
- ✔ **image-present**: local sha256:425ed6d22fe7 vs recorded sha256:425ed6d22fe7
- ✔ **package-integrity**: schema, checksums and files OK
- ✔ **reference-reapplies**: both patches apply to the fresh clone; test files byte-identical
- ✔ **outcomes-consistent**: reference run + 2 reruns; flaky []
- ✔ **harbor-provenance**: commit and patch checksums match; 35 files, 0 changed
- ✔ **harbor-reruns**: oracle rewards [1.0, 1.0, 1.0], nop rewards [0.0, 0.0]

### `petclinic__F-919c01ccc4__csv-export`

- ✔ **commit-pinned**: fresh clone 500158f73241 tree 37586ef83808 vs recorded 37586ef83808
- ✔ **lockfiles**: 2 lockfiles identical
- ✔ **recipe-pinned**: 1 base images, all by digest
- ✔ **image-tag**: recomputed forgebench-env-petclinic:81806fefceba vs recorded forgebench-env-petclinic:81806fefceba; recipe text identical
- ✔ **image-present**: local sha256:425ed6d22fe7 vs recorded sha256:425ed6d22fe7
- ✔ **package-integrity**: schema, checksums and files OK
- ✔ **reference-reapplies**: both patches apply to the fresh clone; test files byte-identical
- ✔ **outcomes-consistent**: reference run + 2 reruns; flaky []
- ✔ **harbor-provenance**: commit and patch checksums match; 35 files, 0 changed
- ✔ **harbor-reruns**: oracle rewards [1.0, 1.0, 1.0], nop rewards [0.0, 0.0]

### `petclinic__F-d148210fc1__uniqueness-rule`

- ✔ **commit-pinned**: fresh clone 500158f73241 tree 37586ef83808 vs recorded 37586ef83808
- ✔ **lockfiles**: 2 lockfiles identical
- ✔ **recipe-pinned**: 1 base images, all by digest
- ✔ **image-tag**: recomputed forgebench-env-petclinic:81806fefceba vs recorded forgebench-env-petclinic:81806fefceba; recipe text identical
- ✔ **image-present**: local sha256:425ed6d22fe7 vs recorded sha256:425ed6d22fe7
- ✔ **package-integrity**: schema, checksums and files OK
- ✔ **reference-reapplies**: both patches apply to the fresh clone; test files byte-identical
- ✔ **outcomes-consistent**: reference run + 2 reruns; flaky []
- ✔ **harbor-provenance**: commit and patch checksums match; 36 files, 0 changed
- ✔ **harbor-reruns**: oracle rewards [1.0, 1.0, 1.0], nop rewards [0.0, 0.0]

### `flashnotes__F-0c48c077fe__crud-gap`

- ✔ **commit-pinned**: fresh clone 4f0b0de337a6 tree 7ed6df1594b6 vs recorded 7ed6df1594b6
- ✔ **lockfiles**: 2 lockfiles identical
- ✔ **recipe-pinned**: 2 base images, all by digest
- ✔ **image-tag**: recomputed forgebench-env-flashnotes:651ba231c285 vs recorded forgebench-env-flashnotes:651ba231c285; recipe text identical
- ✔ **image-present**: local sha256:52e56d2646fb vs recorded sha256:52e56d2646fb
- ✔ **package-integrity**: schema, checksums and files OK
- ✔ **reference-reapplies**: both patches apply to the fresh clone; test files byte-identical
- ✔ **outcomes-consistent**: reference run + 2 reruns; flaky []
- ✔ **harbor-provenance**: commit and patch checksums match; 47 files, 0 changed
- ✔ **harbor-reruns**: oracle rewards [1.0, 1.0, 1.0, 1.0], nop rewards [0.0, 0.0, 0.0]
